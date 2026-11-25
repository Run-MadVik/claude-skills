---
name: rag-build
description: Builds or fixes RAG - chunking, embeddings, hybrid BM25 plus vector, reranking, metadata filters, contextual retrieval, Claude citations, retrieval evals (recall@k, MRR), index refresh. Use when "build a RAG", "retrieval is bad", "add reranking", "chunk these docs", "answers cite the wrong source".
metadata:
  source: https://www.anthropic.com/engineering/contextual-retrieval
  also: https://platform.claude.com/docs/en/build-with-claude/embeddings https://platform.claude.com/docs/en/build-with-claude/search-results https://platform.claude.com/docs/en/build-with-claude/citations https://platform.claude.com/docs/en/build-with-claude/prompt-caching
  verified: 2026-11-25
---

# RAG build

To review an existing pipeline, delegate to the `kit:rag-pipeline-reviewer` agent.

## First: do you need retrieval at all?
- If the knowledge base is under **about 200k tokens** (around 500 pages), Anthropic's advice is to put all of it in the prompt with prompt caching (`/kit:llm-cost-caching`). There's no index to maintain. Build RAG when the corpus is bigger, changes per tenant, or needs access control per document.

## Retrieval eval before tuning (non-negotiable)
- Build a labelled set of 50-200 real queries, each mapped to its gold chunk or document ids. Include hard negatives, multi-hop queries, queries naming exact ids or error codes, and queries with **no answer**.
- Metrics: **recall@k** (did any gold chunk land in the top k you pass to the model), **MRR** (rank of the first gold hit), plus an answer-level faithfulness/groundedness check. Track the "no-answer" slice separately. It should produce a refusal, not a hallucination.
- Evaluate the **production path**: the same query rewriting, filters, top-k, reranker and context truncation. A benchmark that calls the vector store directly proves nothing about what the model sees.
- Version the eval set and record a baseline. Rerun it on every chunking, embedding or reranker change. Changes to chunking or embeddings require a full re-index before you compare.

## Chunking
- Split on structure first (headings, sections, functions, table rows), then by size. Never cut mid-sentence or mid-table. A small overlap (about 10-20%) helps prose. It does nothing for structured records.
- Store `doc_id`, `chunk_id`, a `section path`, `source_url`, `updated_at`, `tenant/ACL` and a content hash with every chunk.
- **Contextual retrieval** (Anthropic): before embedding **and** before BM25-indexing each chunk, prepend a 50-100 token LLM-written context that situates it in the whole document. The reported reduction in top-20 retrieval failures is **35%** with contextual embeddings alone, **49%** when combined with contextual BM25, and **67%** with reranking added. Generate the contexts cheaply by caching the whole document once and looping over its chunks. That is one prompt cache per document, and the cheapest model is fine.

## Embeddings
- Anthropic has **no embedding model**. Its docs point to Voyage AI: `voyage-4-large`/`voyage-4`/`voyage-4-lite`, `voyage-code-4` for code, and `voyage-context-4` for contextualized chunk embeddings. Context lengths are 32k, or 120k with `enable_auto_chunking`. Dimensions are 256, 512, 1024 (default) or 2048. Evaluate other vendors on your eval set too.
- Use asymmetric input types: embed documents with `input_type="document"` and queries with `input_type="query"`. Mixing them up silently lowers recall.
- Voyage vectors are unit-normalized, so dot product equals cosine. Use the cheaper operation. `output_dtype` `int8` or `binary` cuts storage 4x or 32x. Re-check recall@k after quantizing.
- Never mix embedding models or dimensions in one index. A model change means a full re-embed plus a new index, then swap the alias.

## Retrieve, fuse, rerank
- **Hybrid**: BM25 (or another lexical search) plus vector search, merged with reciprocal-rank fusion. Lexical search catches the exact ids, error codes, names and acronyms that embeddings blur.
- **Metadata filters** (tenant, ACL, doc type, date) go **inside** the search query, as a pre-filter. If you filter after top-k, you can end up with zero results, and if you filter in the prompt, you leak data. Enforce ACL in code at retrieval time. The prompt is not an access control.
- **Rerank** a wide candidate set (Anthropic used the top 150) down to the final k with a cross-encoder (Voyage `rerank-3`/`rerank-3-lite`, or Cohere). In Anthropic's tests, passing **20** chunks beat 10 or 5. Tune k on your eval set.
- Deduplicate near-identical chunks (by content hash or cosine above a threshold) before the final k. Otherwise boilerplate crowds out evidence.
- For long multi-topic inputs (a whole document as the query), retrieve per section or sub-question and fuse the results. A single query vector loses the later topics.

## Grounding and citations (Claude)
- Pass retrieved chunks as **`search_result` content blocks** (`source`, `title`, `content`, `citations: {"enabled": true}`). They can go in user content or in a `tool_result`. Claude then cites with your source and title. **All** search results in one request must use the same citations setting.
- Or use `document` blocks with citations. Plain-text and PDF documents get auto-chunked into sentences. Custom-content documents keep your chunk boundaries. `cited_text` doesn't count toward output tokens.
- Citations plus `output_config.format` (structured outputs) returns a **400**. Pick one per request.
- Add an explicit "insufficient context" path. If the top reranked score falls below a threshold tuned on the no-answer slice, return "not found" or ask for more information instead of generating an answer.
- Treat retrieved text as **untrusted** (indirect prompt injection). Keep it out of the system prompt, and never let it trigger tools without a gate.

## Index refresh
- Upsert by `doc_id` with a content hash, and skip unchanged documents. Delete **all** of a document's old chunks when it changes, because the chunk count shifts. Tombstone deletions so that removed documents stop being retrievable.
- Track index freshness (the maximum `updated_at` lag) as a metric. For the BM25 side, confirm the lexical index updates in the same transaction or job as the vectors.

## Failure modes to check first
Recall is fine but answers are wrong: the context is too long, the relevant chunk sits in the middle, or there's no reranker. Correct chunk at rank 30: no hybrid search or reranker. Exact-id queries fail: no lexical search. Wrong tenant's data shows up: a post-filter or a missing ACL filter. Old answers after an update: stale chunks were not deleted. Quality dropped after a model swap: the index mixes embedding models.
