---
name: review
description: Multi-agent stack-aware review of a diff - routes changed files to kit reviewer subagents in parallel, then merges, dedupes and ranks findings into one report. Never fixes. Use when the user says "/kit:review", "review my branch", "review PR 123", "full review before merge".
argument-hint: "[base-ref|PR#|paths]"
disable-model-invocation: true
metadata:
  source: https://code.claude.com/docs/en/sub-agents.md
  also: https://code.claude.com/docs/en/skills.md https://cli.github.com/manual/gh_pr_diff
  verified: 2026-11-25
---

# Review (multi-agent)

Target: $ARGUMENTS

This complements the built-in `/code-review` (bug-focused, effort levels) and `/security-review`. It adds stack-specific reviewers (Django, FastAPI, MySQL, Node), a silent-failure pass and a test-adequacy pass. It reports only: do not edit files, stage, commit or post comments.

## 1. Get the diff
Decide the target from the argument:
- Empty: uncommitted work plus the branch. Base = `git merge-base HEAD origin/main` (fall back to `origin/master`, then local `main`/`master`). Scope = `git diff <base>` (working tree vs base, includes uncommitted) plus untracked files from `git status --porcelain`.
- Digits or a PR URL: `gh pr diff <n> --name-only` for files, `gh pr diff <n>` for the patch. Reviewers read files from the working tree, so if the current branch is not the PR head, say so in the report header and tell reviewers to rely on the patch text.
- A ref (branch, tag, sha): base = that ref; scope = `git diff <ref>`.
- Paths: scope = those files/dirs as they are now (no diff); reviewers review the whole file.

Write the patch to a scratch file (`git diff <base> > <scratchpad>/review.diff`) so every reviewer reads the same text. If nothing changed, print "Nothing to review" and stop. If the diff is over ~3000 changed lines, list the files and ask which to review first.

## 2. Route files to reviewers
Build the list from changed paths and the patch content:

| Signal | Reviewer (subagent_type) |
|---|---|
| any `.py` | `kit:python-reviewer` |
| path matches `models.py`, `serializers.py`, `views.py`, `admin.py`, `settings*`, `*/migrations/*.py`, `urls.py`, or patch/file imports `django` / `rest_framework` | `kit:django-reviewer` |
| file imports `fastapi` (`from fastapi`, `APIRouter`, `Depends(`) | `kit:fastapi-reviewer` |
| `.ts`, `.tsx`, `.js`, `.mjs`, `.cjs`, `prisma/schema.prisma` | `kit:typescript-reviewer` |
| `.sql`, `*/migrations/*`, `alembic/versions/*`, `prisma/migrations/*`, `schema.prisma`, or patch adds ORM queries (`.objects.`, `select(`, `session.execute`, `prisma.`, `raw(`, `text(`) | `kit:database-reviewer` |
| any code change (not only docs/config) | `kit:security-reviewer`, `kit:silent-failure-hunter`, `kit:pr-test-analyzer` |
| agent/LLM code with retrieval (imports of a vector store, embeddings, retriever, `rerank`, chunking) | also `kit:rag-pipeline-reviewer` |

Skip a reviewer whose subagent type is not available and list it under "Not run". Do not route docs-only or lockfile-only diffs to anyone except security-reviewer (lockfiles) and say so.

## 3. Spawn in parallel
Start every selected reviewer in one message, one Agent call each, with `subagent_type` set to the `kit:` name. Each prompt contains:
- The scope: base ref or PR number, the patch file path, and only the files routed to that reviewer (security, silent-failure and test analyzer get all code files).
- "Report in the shared `## Findings` / `## Not checked` format from your instructions. Read-only: do not edit, stage, stash or run anything that writes."
- Which other reviewers are running, so each stays in its lane (e.g. python-reviewer skips ORM checks when django-reviewer runs).

Wait for all of them. If one fails or returns nothing parseable, record it under "Not run" with the reason; do not retry more than once.

## 4. Merge
- Parse each `- [severity: X] path:line — ...` line. Keep the reviewer name with each finding.
- Dedupe: same `path:line` (or lines within 3 of each other describing the same defect) becomes one finding; keep the highest severity and the clearest Failure/Fix, list all reviewers that raised it.
- Drop findings without a concrete Failure scenario, findings on lines outside the diff (unless the diff makes them reachable, which must be stated), and pure style nits a linter catches.
- Do not invent findings of your own. If two reviewers contradict each other, keep both and mark "disputed".
- Rank: critical, high, medium, low; within a level, security before correctness before tests.

## 5. Report
Print exactly:

```
# Review: <target> (<N> files, base <sha7>)
Reviewers: python, django, security, ... | Not run: <name (reason)>

## Critical
1. path:line — defect. Failure: ... Fix: ... [security-reviewer, django-reviewer]
## High
## Medium
## Low

## Not checked
- merged "Not checked" items, deduped

Verdict: BLOCK (any critical/high) | CAUTION (medium only) | CLEAN
```

Omit empty severity sections. End by offering: fix specific items (by number), or run `/code-review` for a second bug-focused pass. Do not start fixing unless the user picks items.
