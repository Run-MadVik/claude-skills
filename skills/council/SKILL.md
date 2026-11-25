---
name: council
description: Four-voice structured disagreement for an ambiguous decision: you plus Skeptic, Pragmatist and Critic subagents with no shared history, then a recommendation with the strongest dissent kept. Use when the user says "council this", "get me second opinions", "argue both sides", or a go/no-go call.
argument-hint: "[decision question]"
disable-model-invocation: true
metadata:
  source: https://code.claude.com/docs/en/sub-agents.md
  verified: 2026-11-25
---

# Council

Question: $ARGUMENTS

For decisions with several credible paths and no obvious winner (ship now vs hold, sync vs async stack, build vs buy, monorepo split, which agent framework). Not for code review (`/code-review`), correctness checks (`/kit:santa-method`), step plans (kit:planner) or full design docs (kit:architect). Factual questions: just answer.

## Steps
1. **Sharpen the question.** One sentence: what is decided, the constraints, what success looks like. If it's too vague to answer, ask the user one clarifying question first.
2. **Pack minimal context.** Only the facts that change the answer: relevant file excerpts, numbers, deadlines. Not the conversation transcript. That isolation is the anti-anchoring mechanism.
3. **Write your own position first** (you are the Architect voice: correctness, maintainability, long-term cost): position, three reasons, main risk. Do this before reading the others.
4. **Spawn three subagents in parallel** in one message (general-purpose Agent calls), each with the same question and context and one role:
   - Skeptic: challenge the framing, break assumptions, propose the simplest credible alternative, including "don't do it".
   - Pragmatist: shipping speed, operational reality, what the team can run at 3am.
   - Critic: failure modes, edge cases, downside and irreversibility.
   Each returns: Position (1-2 sentences), Reasoning (3 bullets), Biggest risk of their own recommendation, One thing the others will miss. Under 300 words, no hedging.
5. **Synthesize honestly.** Show all four positions before the verdict. Don't dismiss a voice without a reason. If two voices oppose your initial position, treat it as signal and say whether it changed your mind. Always keep the strongest dissent.

## Output
```
## Council: <decision>
Architect: <position> — <why>
Skeptic: <position> — <why>
Pragmatist: <position> — <why>
Critic: <position> — <why>

Consensus: <where they agree>
Strongest dissent: <the best argument against the recommendation>
Premise check: <did the Skeptic reframe the question? accepted or not, why>
Recommendation: <one path> — revisit if <observable trigger>
```
Keep it phone-screen short. One round by default; for a follow-up round, send a narrower question and give the Skeptic as little prior verdict as possible.
