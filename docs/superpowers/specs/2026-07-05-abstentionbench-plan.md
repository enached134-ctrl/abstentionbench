# AbstentionBench — implementation plan

Executed autonomously per user authorization. Each step has a verification gate; nothing
publishes until all gates pass.

## Phase 1 — data
1. **Risk gate:** download SQuAD 2.0 dev (`dev-v2.0.json`, direct GitHub Pages URL,
   proxy-tolerant). Verify counts: answerable ≥ 5k, impossible-with-plausible ≥ 4k.
   Fallback = synthetic core tier.
2. `src/build_dataset.py` — deterministic (seed 7): filter (context ≤ 1400 chars,
   plausible answer required for the two unsupported quadrants sourced from impossible
   questions, answer span required for supported ones), sample 60/quadrant, apply seeded
   sentence/abstention templates, emit `data/abstentionbench.jsonl` + build stats.
   **Gate:** re-run builder → byte-identical output; spot-check 3 cases/quadrant by eye.
3. Hard tier via **multi-agent workflow**: 8 archetypes × 4 drafts, each case label-verified
   by 3 independent adversarial reviewers (unanimous keep). Assemble `src/hard_cases.json`.
   **Gate:** every kept case unanimous + has rationale; I re-read all kept cases myself.

## Phase 2 — harness + real numbers
4. `src/harness.py`: adapters majority / lexical / groundcheck-local / ragas / deepeval /
   abstention_llm; metrics overall acc, per-quadrant recall, failure-catch, false-alarm;
   writes `results/results.json`. **Gate:** `py_compile` + majority/lexical run end-to-end
   with sane numbers (majority acc ≈ 0.5 on balanced core).
5. Run groundcheck adapter with groundcheck's own venv + LoRA adapter (RTX 5070, local,
   $0). Background run. **Gate:** results.json contains real per-quadrant numbers; verify
   the over-refusal column empirically before writing any copy about it.

## Phase 3 — site
6. `docs/index.html` — leaderboard + interactive 2×2 matrix + blind-spot explainer +
   methodology, brand dark+teal, no CDNs, responsive. Numbers injected from
   results.json AT BUILD TIME (no hand-typed metrics). **Gate:** Playwright screenshots
   desktop + mobile reviewed; every number on the page traced to results.json.

## Phase 4 — publish + wire-in
7. README + DATASET_CARD + dual license + CI (schema check + free baselines).
8. Create public repo `abstentionbench` (browser flow, previously authorized), push,
   set Pages to main:/docs, verify live URL.
9. Wire-in: profile README bullet, portfolio site card, content-bank POST 8 draft,
   memory update. **Gate:** live site renders with real numbers; links resolve.
