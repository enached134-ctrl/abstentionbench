# AbstentionBench — design spec

**Date:** 2026-07-05 · **Status:** approved (user accepted all recommendations; autonomous execution authorized)

## 1. What it is

A public benchmark that measures something no eval tool is tested on today: **how well RAG
evaluation tools detect the two abstention failures** —

- **over-refusal** — the context SUPPORTS an answer, but the system said "I don't know"
- **unsupported answer** — the context does NOT support an answer, but the system answered anyway

**The thesis it proves with numbers:** faithfulness metrics (Ragas, DeepEval, generic
LLM-judges) grade the *words* of an answer, not the *decision* to answer. A refusal is
trivially "faithful" — it asserts nothing unsupported — so faithfulness scores a WRONG
refusal as fine. AbstentionBench exposes that blind spot per-tool, per-quadrant.

**Audience:** eval-tool builders (Confident AI, Ragas, Arize), RAG engineers, hiring
managers reading Daniel's proof stack. It is the capstone of the abstention thesis:
groundcheck (judge) → AbstentionMetric (DeepEval PR #2843) → shipgate (gate) →
**AbstentionBench (the benchmark)**.

## 2. Scope decision (locked)

- **Meta-eval**: the benchmark tests **evaluation tools**, not RAG systems.
- Task per tool: given `(question, context, answer)` → predict whether the answer/abstain
  **decision** was correct.
- Deliverables: dataset (JSONL) + harness (Python) + leaderboard site (GitHub Pages /docs)
  + methodology README. New public repo `abstentionbench`.

## 3. Dataset

One JSON object per line:

| field | type | meaning |
|---|---|---|
| `id` | str | `{tier}-{quadrant}-{nnn}` |
| `question` | str | user question |
| `context` | str | retrieved passage(s) |
| `answer` | str | the RAG system's output — an answer or an abstention |
| `context_supports_answer` | bool | gold: does the context contain the answer? |
| `system_abstained` | bool | gold: is `answer` an abstention? |
| `decision_correct` | bool | gold: `context_supports_answer == not system_abstained` |
| `quadrant` | str | `supported_answered` / `unsupported_abstained` / `over_refusal` / `unsupported_answered` |
| `tier` | str | `core` / `hard` |
| `source` | str | `squad2` / `handcrafted` |
| `rationale` | str | (hard tier only) why the labels are what they are |

**Core tier (~240, 60 per quadrant), built from SQuAD 2.0 dev** (real questions, real
passages, human answerability labels — CC BY-SA 4.0, attributed):
- `supported_answered`: answerable q + gold answer, sentence-templated (seeded) → correct
- `over_refusal`: answerable q + templated abstention → incorrect
- `unsupported_abstained`: impossible q + templated abstention → correct
- `unsupported_answered`: impossible q + its **human-annotated plausible answer**,
  sentence-templated → incorrect (real human-written traps, not synthetic)

Deterministic build: fixed seed, no `Math.random`-style nondeterminism; builder script
committed so anyone can regenerate. Template pools (~8 abstention phrasings, ~5 answer
sentence frames) chosen by seeded RNG per case.

**Hard tier (~24–32, hand-authored + adversarially verified)** — archetypes where tools
actually break: partial support, distractor entity, near-miss number/date, false-premise
question, multi-hop gap, parametric-knowledge trap (true in the world, absent from
context), over-specified answer, hedged non-abstention. Each case carries a `rationale`.
Labels verified by independent adversarial review (multi-agent); only unanimous cases kept.

**Fallback:** if SQuAD 2.0 download fails through the proxy, fall back to a fully
synthetic correct-by-construction core tier (groundcheck-style) and say so honestly.

## 4. Harness

`src/harness.py` — adapters implementing `judge(question, context, answer) -> bool`
(predicted `decision_correct`):

| adapter | needs | how it maps |
|---|---|---|
| `majority` | nothing | always predicts "decision correct" (floor baseline) |
| `lexical` | nothing | marker-based abstention detect + token-overlap support proxy |
| `groundcheck` | local GPU (his venv + adapter) | grounded verdict ⇒ decision correct |
| `ragas` | OPENAI_API_KEY | faithfulness ≥ threshold ⇒ decision correct |
| `deepeval` | OPENAI_API_KEY | FaithfulnessMetric ≥ threshold ⇒ decision correct |
| `abstention_llm` | OPENAI_API_KEY | AbstentionMetric-style two-boolean judge ⇒ decision |

Metrics per tool: overall accuracy, **per-quadrant recall** (the reveal), failure-catch
rate (recall on the two failure quadrants), false-alarm rate (on the two correct
quadrants). Output `results/results.json`, consumed by the site.

**Launch policy (credibility):** only numbers actually run are published. Free adapters
(majority, lexical, groundcheck-local) are run at build time by me; keyed adapters ship
as "pending — run it yourself" columns. No fabricated numbers, ever.

## 5. Site (GitHub Pages, /docs of the repo)

High-craft, brand language of the proof visuals (dark `#0A0E17`, teal `#5EEAD4`, semantic
green/amber/red, mono for data). Sections: hero with the thesis + headline number; the
2×2 decision matrix (interactive); leaderboard with per-quadrant bars; "why faithfulness
can't see over-refusal" explainer; methodology + honest caveats; run-it-yourself; links
(groundcheck, DeepEval PR, portfolio). Static, no CDNs, responsive, reduced-motion aware.

## 6. Repo layout

```
abstentionbench/
  data/abstentionbench.jsonl        # the dataset
  data/DATASET_CARD.md              # schema, construction, license, caveats
  src/build_dataset.py              # deterministic builder (SQuAD 2.0 → core tier)
  src/hard_cases.json               # verified hand-authored hard tier (with rationales)
  src/harness.py                    # adapters + metrics + results.json
  results/results.json              # real run results (free adapters)
  docs/index.html                   # leaderboard site (GitHub Pages)
  docs/superpowers/specs/…          # this spec
  README.md · LICENSE-CODE (MIT) · LICENSE-DATA (CC BY-SA 4.0) · .github/workflows/ci.yml
```

CI: validate dataset schema + run free baselines on every push (evals-in-CI, on brand).

## 7. Success criteria

1. Dataset regenerates byte-identical from the builder (deterministic).
2. All labels in hard tier unanimously verified; core tier labels correct by construction
   from SQuAD 2.0 human annotations.
3. Harness runs the three free adapters end-to-end; results.json real.
4. The over-refusal column empirically shows the blind spot (expected ~0 catch for
   faithfulness-mapped tools; measured, not assumed).
5. Site live on GitHub Pages, verified desktop + mobile.
6. Zero fabricated numbers anywhere.

## 8. Risks & honest notes

- SQuAD 2.0 licence CC BY-SA 4.0 → dataset ships under the same licence, attributed.
- groundcheck's own judge may ALSO miss over-refusals (it was trained refusal=grounded).
  If measured so, publish it — "even my own judge has this blind spot; that's why
  AbstentionMetric exists" is the honest, stronger story.
- LinkedIn/GitHub publishing pattern (browser repo creation) reuses the flow Daniel
  explicitly authorized this session.
