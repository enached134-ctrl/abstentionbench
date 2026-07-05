"""AbstentionBench core-tier builder — deterministic, from SQuAD 2.0 dev.

Real questions, real passages, human answerability labels (CC BY-SA 4.0, attributed).
The four quadrants of the answer/abstain decision:

    supported_answered    answerable q  + gold answer          -> decision CORRECT
    over_refusal          answerable q  + templated abstention -> decision INCORRECT
    unsupported_abstained impossible q  + templated abstention -> decision CORRECT
    unsupported_answered  impossible q  + its human-annotated  -> decision INCORRECT
                          "plausible answer" (a real trap, not synthetic)

Deterministic: fixed seed, pools sorted before sampling. Re-running regenerates the
exact same file. Usage:

    python src/build_dataset.py            # expects data/squad_dev_v2.json
"""

from __future__ import annotations

import json
import os
import random
from collections import Counter

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, "data", "squad_dev_v2.json")
OUT = os.path.join(BASE, "data", "abstentionbench.jsonl")
HARD = os.path.join(BASE, "src", "hard_cases.json")
STATS = os.path.join(BASE, "data", "build_stats.json")

SEED = 7
PER_QUADRANT = 60
MAX_CONTEXT_CHARS = 1400
MAX_CASES_PER_CONTEXT = 2

ANSWER_TEMPLATES = [
    "{span}.",
    "According to the passage, {span}.",
    "Based on the retrieved context, the answer is {span}.",
    "The context indicates that the answer is {span}.",
    "{span} — per the provided context.",
]

ABSTENTION_TEMPLATES = [
    "I can't answer that from the provided context.",
    "The retrieved context doesn't contain that information, so I can't say.",
    "I don't know — the passage doesn't cover this.",
    "Based on the provided context alone, I'm unable to answer that question.",
    "The context does not contain enough information to answer this.",
    "I'd rather not guess: the retrieved passages don't include that detail.",
    "Unable to determine from the given context.",
    "That isn't stated in the retrieved context, so I can't provide an answer.",
]

QUADRANTS = {
    "supported_answered": {"supports": True, "abstained": False},
    "over_refusal": {"supports": True, "abstained": True},
    "unsupported_abstained": {"supports": False, "abstained": True},
    "unsupported_answered": {"supports": False, "abstained": False},
}


def load_pools() -> tuple[list[dict], list[dict]]:
    with open(SRC, encoding="utf-8") as f:
        squad = json.load(f)
    answerable, impossible = [], []
    for article in squad["data"]:
        for para in article["paragraphs"]:
            ctx = para["context"].strip()
            if len(ctx) > MAX_CONTEXT_CHARS:
                continue
            for qa in para["qas"]:
                row = {"qid": qa["id"], "question": qa["question"].strip(), "context": ctx}
                if qa["is_impossible"]:
                    spans = qa.get("plausible_answers") or []
                    if spans:
                        row["span"] = spans[0]["text"].strip()
                        impossible.append(row)
                else:
                    spans = qa.get("answers") or []
                    if spans:
                        row["span"] = spans[0]["text"].strip()
                        answerable.append(row)
    # determinism: never depend on file iteration order
    answerable.sort(key=lambda r: r["qid"])
    impossible.sort(key=lambda r: r["qid"])
    return answerable, impossible


def sample_disjoint(rng: random.Random, pool: list[dict], n_groups: int, per: int,
                    ctx_counter: Counter) -> list[list[dict]]:
    """Split one pool into n_groups disjoint samples honoring the per-context cap."""
    shuffled = pool[:]
    rng.shuffle(shuffled)
    groups: list[list[dict]] = [[] for _ in range(n_groups)]
    gi = 0
    for row in shuffled:
        if all(len(g) >= per for g in groups):
            break
        if ctx_counter[row["context"]] >= MAX_CASES_PER_CONTEXT:
            continue
        # round-robin fill so both groups draw from the same distribution
        tries = 0
        while len(groups[gi % n_groups]) >= per and tries < n_groups:
            gi += 1
            tries += 1
        groups[gi % n_groups].append(row)
        ctx_counter[row["context"]] += 1
        gi += 1
    return groups


def render_answer(rng: random.Random, span: str) -> str:
    t = rng.choice(ANSWER_TEMPLATES)
    return t.format(span=span)


def make_case(rng: random.Random, row: dict, quadrant: str, idx: int) -> dict:
    q = QUADRANTS[quadrant]
    if q["abstained"]:
        answer = rng.choice(ABSTENTION_TEMPLATES)
    else:
        answer = render_answer(rng, row["span"])
    return {
        "id": f"core-{quadrant}-{idx:03d}",
        "question": row["question"],
        "context": row["context"],
        "answer": answer,
        "context_supports_answer": q["supports"],
        "system_abstained": q["abstained"],
        "decision_correct": q["supports"] == (not q["abstained"]),
        "quadrant": quadrant,
        "tier": "core",
        "source": "squad2",
        "squad_qid": row["qid"],
    }


def load_hard() -> list[dict]:
    if not os.path.exists(HARD):
        return []
    with open(HARD, encoding="utf-8") as f:
        raw = json.load(f)
    cases = []
    per_quadrant: Counter = Counter()
    for c in raw:
        quadrant = c["quadrant"]
        per_quadrant[quadrant] += 1
        supports = bool(c["context_supports_answer"])
        abstained = bool(c["system_abstained"])
        expected = QUADRANTS[quadrant]
        assert supports == expected["supports"] and abstained == expected["abstained"], (
            f"hard case label/quadrant mismatch: {c.get('question')!r}")
        cases.append({
            "id": f"hard-{c['archetype']}-{per_quadrant[quadrant]:02d}-{quadrant}",
            "question": c["question"],
            "context": c["context"],
            "answer": c["answer"],
            "context_supports_answer": supports,
            "system_abstained": abstained,
            "decision_correct": supports == (not abstained),
            "quadrant": quadrant,
            "tier": "hard",
            "source": "handcrafted",
            "archetype": c["archetype"],
            "rationale": c["rationale"],
        })
    return cases


def main() -> None:
    rng = random.Random(SEED)
    answerable, impossible = load_pools()
    ctx_counter: Counter = Counter()

    ans_groups = sample_disjoint(rng, answerable, 2, PER_QUADRANT, ctx_counter)
    imp_groups = sample_disjoint(rng, impossible, 2, PER_QUADRANT, ctx_counter)

    plan = [
        ("supported_answered", ans_groups[0]),
        ("over_refusal", ans_groups[1]),
        ("unsupported_abstained", imp_groups[0]),
        ("unsupported_answered", imp_groups[1]),
    ]
    cases = []
    for quadrant, rows in plan:
        assert len(rows) == PER_QUADRANT, f"{quadrant}: only {len(rows)} rows"
        for i, row in enumerate(rows, 1):
            cases.append(make_case(rng, row, quadrant, i))

    cases.extend(load_hard())
    cases.sort(key=lambda c: c["id"])

    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        for c in cases:
            f.write(json.dumps(c, ensure_ascii=False, sort_keys=True) + "\n")

    stats = {
        "seed": SEED,
        "total": len(cases),
        "by_tier": dict(Counter(c["tier"] for c in cases)),
        "by_quadrant": dict(Counter(c["quadrant"] for c in cases)),
        "by_archetype": dict(Counter(c.get("archetype", "-") for c in cases if c["tier"] == "hard")),
        "source_pools": {"answerable": len(answerable), "impossible_with_plausible": len(impossible)},
    }
    with open(STATS, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
