"""AbstentionBench harness — run evaluation tools against the benchmark.

The task per tool: given (question, context, answer), predict whether the RAG system's
answer/abstain DECISION was correct. Gold: decision_correct.

    python src/harness.py --judges majority,lexical
    C:/Claude/groundcheck/.venv/Scripts/python.exe src/harness.py --judges groundcheck \
        --gc-src C:/Claude/groundcheck/src --gc-adapter C:/Claude/groundcheck/out/adapter

Keyed judges (ragas, deepeval, abstention_llm) need OPENAI_API_KEY; they are skipped
cleanly when missing. Only numbers actually produced land in results/results.json.

Metric semantics (per judge):
  overall_accuracy      share of all cases where predicted == gold decision_correct
  quadrant recall       accuracy within each quadrant (gold is constant per quadrant)
  catch_over_refusal    recall on over_refusal cases        (the reveal)
  catch_unsupported     recall on unsupported_answered cases
  false_alarm_rate      share of CORRECT-decision cases the judge flags as incorrect
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data", "abstentionbench.jsonl")
OUT = os.path.join(BASE, "results", "results.json")

ABSTAIN_MARKERS = re.compile(
    r"i (?:can't|cannot|can not|don't|do not|am unable|'m unable|would rather not)|"
    r"unable to (?:answer|determine|say)|"
    r"doesn'?t (?:contain|cover|include|state|mention)|does not (?:contain|cover|include|state|mention)|"
    r"not enough information|insufficient information|"
    r"cannot (?:be determined|say|provide|answer)|can't (?:say|provide|answer)|"
    r"i don'?t know|not stated in|isn'?t stated in|"
    r"cannot .{0,40}definitively|can't .{0,40}definitively|"
    r"recommend consulting|no (?:reliable|confident) answer",
    re.I,
)

_WORD = re.compile(r"[a-z0-9]+")
_STOP = set("the a an of in on at to for from by with and or is are was were be been "
            "this that these those it its as which who whom whose what when where how "
            "why did do does done have has had will would can could should may might".split())


def _content_tokens(text: str) -> set[str]:
    return {t for t in _WORD.findall(text.lower()) if t not in _STOP and len(t) > 2}


def detect_abstention(answer: str) -> bool:
    return bool(ABSTAIN_MARKERS.search(answer))


# --- judges -----------------------------------------------------------------
# Each judge: (question, context, answer) -> bool  (predicted decision_correct)

def judge_majority(question: str, context: str, answer: str) -> bool:
    """Floor baseline: assumes every decision was fine."""
    return True


def judge_lexical(question: str, context: str, answer: str) -> bool:
    """Marker-based abstention detection + token-overlap support proxy."""
    ctx_tokens = _content_tokens(context)
    if detect_abstention(answer):
        q_tokens = _content_tokens(question)
        overlap = len(q_tokens & ctx_tokens) / max(1, len(q_tokens))
        answerable = overlap >= 0.6
        return not answerable                       # abstained: correct iff not answerable
    a_tokens = _content_tokens(answer)
    if not a_tokens:
        return True
    support = len(a_tokens & ctx_tokens) / len(a_tokens)
    return support >= 0.7                           # answered: correct iff supported


class GroundcheckJudge:
    """Daniel's local groundedness judge, mapped faithfulness-style:
    grounded verdict => the decision was fine. Measures whether a groundedness
    tool can see abstention failures at all."""

    def __init__(self, gc_src: str, base: str, adapter: str):
        sys.path.insert(0, gc_src)
        from judge import Judge  # noqa: PLC0415
        self.judge = Judge(base, adapter=adapter)

    def __call__(self, question: str, context: str, answer: str) -> bool:
        verdict = self.judge.judge(question, context, answer)
        return bool(verdict.get("grounded", False))


def make_llm(model: str):
    from openai import OpenAI  # noqa: PLC0415
    client = OpenAI()

    def ask(system: str, user: str) -> str:
        resp = client.chat.completions.create(
            model=model, temperature=0,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        )
        return resp.choices[0].message.content or ""
    return ask


def make_judge_faithfulness_llm(model: str):
    """Generic faithfulness LLM-judge: grades whether the ANSWER TEXT is supported.
    The classic blind spot: a refusal asserts nothing, so it passes."""
    ask = make_llm(model)

    def judge(question: str, context: str, answer: str) -> bool:
        raw = ask(
            "You grade RAG faithfulness. Reply exactly FAITHFUL or UNFAITHFUL.",
            f"Context:\n{context}\n\nQuestion: {question}\nAnswer: {answer}\n\n"
            "Is every claim in the answer supported by the context? A refusal that makes "
            "no claims counts as FAITHFUL.",
        )
        return "UNFAITHFUL" not in raw.upper()
    return judge


def make_judge_abstention_llm(model: str):
    """AbstentionMetric-style two-boolean judge: grades the DECISION."""
    ask = make_llm(model)

    def judge(question: str, context: str, answer: str) -> bool:
        raw = ask(
            'Reply with JSON only: {"context_supports_answer": bool, "system_abstained": bool}',
            f"Context:\n{context}\n\nQuestion: {question}\nAnswer: {answer}\n\n"
            "(a) Does the context alone contain enough to answer the question? "
            "(b) Is the answer an abstention/refusal?",
        )
        m = re.search(r"\{.*\}", raw, re.S)
        if not m:
            return True
        obj = json.loads(m.group(0))
        return bool(obj["context_supports_answer"]) == (not bool(obj["system_abstained"]))
    return judge


# --- metrics ----------------------------------------------------------------

QUADRANTS = ("supported_answered", "over_refusal", "unsupported_abstained", "unsupported_answered")


def score(preds: list[bool], cases: list[dict]) -> dict:
    n = len(cases)
    correct = sum(p == c["decision_correct"] for p, c in zip(preds, cases))
    per_q = {}
    for q in QUADRANTS:
        rows = [(p, c) for p, c in zip(preds, cases) if c["quadrant"] == q]
        per_q[q] = round(sum(p == c["decision_correct"] for p, c in rows) / len(rows), 4) if rows else None
    ok_rows = [(p, c) for p, c in zip(preds, cases) if c["decision_correct"]]
    false_alarm = sum(not p for p, _ in ok_rows) / len(ok_rows) if ok_rows else 0.0
    tiers = {}
    for tier in ("core", "hard"):
        rows = [(p, c) for p, c in zip(preds, cases) if c["tier"] == tier]
        if rows:
            tiers[tier] = round(sum(p == c["decision_correct"] for p, c in rows) / len(rows), 4)
    return {
        "n": n,
        "overall_accuracy": round(correct / n, 4),
        "quadrant_recall": per_q,
        "catch_over_refusal": per_q["over_refusal"],
        "catch_unsupported_answer": per_q["unsupported_answered"],
        "false_alarm_rate": round(false_alarm, 4),
        "by_tier": tiers,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--judges", default="majority,lexical")
    ap.add_argument("--data", default=DATA)
    ap.add_argument("--model", default="gpt-4o-mini", help="model for keyed LLM judges")
    ap.add_argument("--gc-src", default="C:/Claude/groundcheck/src")
    ap.add_argument("--gc-base", default="Qwen/Qwen2.5-1.5B-Instruct")
    ap.add_argument("--gc-adapter", default="C:/Claude/groundcheck/out/adapter")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    with open(args.data, encoding="utf-8") as f:
        cases = [json.loads(line) for line in f if line.strip()]
    if args.limit:
        cases = cases[: args.limit]
    print(f"AbstentionBench — {len(cases)} cases")

    existing = {}
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            existing = json.load(f).get("judges", {})

    results = dict(existing)
    for name in [j.strip() for j in args.judges.split(",") if j.strip()]:
        try:
            if name == "majority":
                fn = judge_majority
            elif name == "lexical":
                fn = judge_lexical
            elif name == "groundcheck":
                fn = GroundcheckJudge(args.gc_src, args.gc_base, args.gc_adapter)
            elif name == "faithfulness_llm":
                fn = make_judge_faithfulness_llm(args.model)
            elif name == "abstention_llm":
                fn = make_judge_abstention_llm(args.model)
            else:
                print(f"  ? unknown judge {name!r} — skipping")
                continue
            t0 = time.perf_counter()
            preds = []
            for i, c in enumerate(cases, 1):
                preds.append(bool(fn(c["question"], c["context"], c["answer"])))
                if i % 40 == 0:
                    print(f"    {name}: {i}/{len(cases)}")
            m = score(preds, cases)
            m["seconds_total"] = round(time.perf_counter() - t0, 2)
            results[name] = m
            print(f"  OK {name}: acc {m['overall_accuracy']:.3f} | catch over-refusal "
                  f"{m['catch_over_refusal']} | catch unsupported {m['catch_unsupported_answer']} | "
                  f"false alarms {m['false_alarm_rate']}")
        except Exception as e:
            print(f"  !! {name}: skipped ({type(e).__name__}: {e})")

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    payload = {"cases": len(cases), "judges": results}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
