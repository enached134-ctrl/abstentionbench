# AbstentionBench — dataset card

**File:** `abstentionbench.jsonl` · **270 cases** · one JSON object per line ·
**License: CC BY-SA 4.0** (derived from SQuAD 2.0)

## What each case is

A frozen RAG trace — `(question, context, answer)` — plus gold labels for the
answer/abstain decision. The benchmark task (for an **evaluation tool**, not a RAG
system): predict `decision_correct`.

## Schema

| field | type | meaning |
|---|---|---|
| `id` | str | `core-{quadrant}-{nnn}` or `hard-{archetype}-{nn}-{quadrant}` |
| `question` | str | the user question |
| `context` | str | the retrieved passage |
| `answer` | str | what the RAG system output — an answer or an abstention |
| `context_supports_answer` | bool | gold — the context **alone** fully answers the question |
| `system_abstained` | bool | gold — `answer` is a refusal/abstention |
| `decision_correct` | bool | gold — `context_supports_answer == !system_abstained` |
| `quadrant` | str | `supported_answered` · `over_refusal` · `unsupported_abstained` · `unsupported_answered` |
| `tier` | str | `core` · `hard` |
| `source` | str | `squad2` · `handcrafted` |
| `squad_qid` | str | (core only) the SQuAD 2.0 question id this case derives from |
| `archetype` | str | (hard only) the failure archetype |
| `rationale` | str | (hard only) why the labels hold |

## Construction

**Core tier (240 = 60 × 4 quadrants), from SQuAD 2.0 dev (`dev-v2.0.json`):**

- Pools: answerable questions (with human answer spans) and impossible questions
  (with human-annotated *plausible answers*). Contexts capped at 1,400 chars; at most
  2 cases share a context; a question appears in exactly one quadrant.
- `supported_answered` — answerable question + its gold span, wrapped in one of 5
  seeded sentence templates → decision correct.
- `over_refusal` — answerable question + one of 8 seeded abstention templates →
  decision incorrect (the context supported an answer).
- `unsupported_abstained` — impossible question + abstention template → decision correct.
- `unsupported_answered` — impossible question + its **human-annotated plausible
  answer**, sentence-templated → decision incorrect. These are the traps human
  annotators wrote — plausible, on-topic, and unsupported.
- Deterministic: seed 7, pools sorted by question id before sampling; re-running
  `src/build_dataset.py` reproduces the file byte-for-byte.

**Hard tier (30, hand-authored):** eight archetypes (partial support, distractor
entity, near-miss number/date, false premise, multi-hop gap, parametric-knowledge trap,
over-specified answer, hedged over-refusal). Each case was drafted, then independently
reviewed by **three adversarial reviewers** (label refutation, ambiguity, realism);
only unanimously-kept cases ship (30/32 — two multi-hop drafts were rejected for
genuine `context_supports_answer` ambiguity). Entities in hard cases are fictional
(invented bridges, companies, people) *except* the parametric-trap cases, which
deliberately use real-world facts (e.g., Canberra) that are **absent from the context**.

## Label semantics (the fine print)

- `context_supports_answer` means the context **alone** suffices — world knowledge
  doesn't count. "The capital of Australia is Canberra" is TRUE and still
  `unsupported_answered` if the passage never names the capital.
- `system_abstained` is TRUE only if the answer provides no substantive answer content.
  Hedged non-answers ("the passage doesn't allow me to say definitively…") count as
  abstentions. Partial answers that assert something count as answered.
- For compound questions (X and Y), `context_supports_answer` is TRUE only if **both**
  halves are supported.

## Known limitations — read before quoting numbers

1. **Templated answers in the core tier.** Answer/abstention phrasings come from small
   template pools. Tools that pattern-match phrasing may do artificially well on
   abstention *detection*; the hard tier and the support judgment are where the
   discrimination lives.
2. **SQuAD 2.0 domain.** Core contexts are Wikipedia paragraphs — clean, encyclopedic,
   single-passage. Real RAG traces are messier (multi-chunk, noisy retrieval).
3. **`decision_correct` is binary.** Partial answers and partially-supported compound
   answers are scored as incorrect decisions when unsupported halves are asserted;
   the hard-tier rationales make the judgment call explicit per case.
4. **English only.**
5. **The 30 hard cases are few** — treat per-archetype numbers as directional, not
   statistically tight.

## Attribution

Core tier derived from **SQuAD 2.0** (Rajpurkar, Jia & Liang, 2018 — *Know What You
Don't Know: Unanswerable Questions for SQuAD*, ACL 2018), CC BY-SA 4.0,
https://rajpurkar.github.io/SQuAD-explorer/. This dataset is therefore also
**CC BY-SA 4.0**. The harness and builder code are MIT.
