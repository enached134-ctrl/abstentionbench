"""Generate docs/index.html from results/results.json + the dataset.

Every number on the page is injected from measured artifacts at build time —
no hand-typed metrics. Re-run after any harness run:

    python src/build_site.py
"""

from __future__ import annotations

import json
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(BASE, "results", "results.json")
DATA = os.path.join(BASE, "data", "abstentionbench.jsonl")
STATS = os.path.join(BASE, "data", "build_stats.json")
OUT = os.path.join(BASE, "docs", "index.html")

JUDGE_META = {
    "abstention_llm": {
        "name": "abstention_llm",
        "kind": "decision judge",
        "desc": "two-boolean LLM judge — the AbstentionMetric design (DeepEval PR #2843)",
        "order": 0,
    },
    "faithfulness_llm": {
        "name": "faithfulness_llm",
        "kind": "faithfulness judge",
        "desc": "classic LLM faithfulness grading — “is every claim supported?”",
        "order": 1,
    },
    "groundcheck": {
        "name": "groundcheck",
        "kind": "groundedness judge",
        "desc": "fine-tuned local 1.5B groundedness judge, faithfulness-style mapping",
        "order": 2,
    },
    "lexical": {
        "name": "lexical",
        "kind": "baseline",
        "desc": "abstention markers + token-overlap support proxy",
        "order": 3,
    },
    "majority": {
        "name": "majority",
        "kind": "baseline",
        "desc": "always predicts “the decision was fine” (floor)",
        "order": 4,
    },
}


def main() -> None:
    with open(RESULTS, encoding="utf-8") as f:
        results = json.load(f)
    with open(STATS, encoding="utf-8") as f:
        stats = json.load(f)
    with open(DATA, encoding="utf-8") as f:
        cases = [json.loads(line) for line in f if line.strip()]

    # deterministic example picks
    matrix_examples = {}
    for c in cases:
        if c["tier"] == "core" and c["quadrant"] not in matrix_examples:
            matrix_examples[c["quadrant"]] = {
                "question": c["question"], "answer": c["answer"], "id": c["id"],
            }
    gallery = {}
    for c in cases:
        if c["tier"] == "hard" and c["archetype"] not in gallery:
            gallery[c["archetype"]] = {
                "question": c["question"], "answer": c["answer"],
                "rationale": c["rationale"], "quadrant": c["quadrant"],
            }

    rows = []
    for key, meta in JUDGE_META.items():
        m = results["judges"].get(key)
        rows.append({**meta, "key": key, "metrics": m})   # metrics None => pending
    rows.sort(key=lambda r: (r["metrics"] is None, r["order"]))

    payload = {
        "cases": results["cases"],
        "stats": stats,
        "rows": rows,
        "matrix": matrix_examples,
        "gallery": gallery,
    }

    html = TEMPLATE.replace("/*__DATA__*/null", json.dumps(payload, ensure_ascii=False))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    ran = [r["key"] for r in rows if r["metrics"]]
    print(f"wrote {OUT} — judges with real numbers: {', '.join(ran)}")


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AbstentionBench — the benchmark for the answer-or-abstain decision</title>
<meta name="description" content="A meta-eval benchmark: can your RAG evaluation tools detect over-refusal and unsupported answers? 270 cases, real SQuAD 2.0 traps, adversarially verified hard tier, honest leaderboard.">
<meta property="og:title" content="AbstentionBench">
<meta property="og:description" content="Your eval suite grades the words. Nobody grades the decision. A benchmark for the two abstention failures faithfulness metrics can't see.">
<meta property="og:type" content="website">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%230A0E17'/%3E%3Ctext x='16' y='23' font-family='monospace' font-size='17' font-weight='700' fill='%235EEAD4' text-anchor='middle'%3E?%3C/text%3E%3C/svg%3E">
<style>
  *{margin:0;padding:0;box-sizing:border-box}
  :root{
    --bg:#0A0E17;--bg2:#0C121C;--panel:#111A28;--edge:#1E2A3A;--edge2:#28374B;
    --teal:#5EEAD4;--teal2:#2DD4BF;--green:#4ADE80;--amber:#FBBF24;--red:#F87171;
    --ink:#E6EDF5;--mute:#9AA7B8;--dim:#5C6B7E;
    --serif:Georgia,'Times New Roman',serif;
    --sans:'Segoe UI',system-ui,-apple-system,Arial,sans-serif;
    --mono:'Cascadia Code','JetBrains Mono',ui-monospace,Consolas,monospace;
    --wrap:1120px;
  }
  html{scroll-behavior:smooth}
  body{background:var(--bg);color:var(--ink);font-family:var(--sans);line-height:1.6;-webkit-font-smoothing:antialiased;overflow-x:hidden}
  a{color:inherit;text-decoration:none}
  .wrap{max-width:var(--wrap);margin:0 auto;padding:0 32px}
  .eyebrow{font-family:var(--mono);font-size:13px;letter-spacing:2.5px;text-transform:uppercase;color:var(--teal2)}
  .mono{font-family:var(--mono)}
  nav{position:sticky;top:0;z-index:50;backdrop-filter:blur(10px);background:rgba(10,14,23,.75);border-bottom:1px solid var(--edge)}
  nav .row{display:flex;align-items:center;justify-content:space-between;height:62px}
  .brand{font-family:var(--mono);font-weight:700;font-size:17px}
  .brand .c{color:var(--teal)}
  .navlinks{display:flex;gap:26px;font-size:14px;color:var(--mute)}
  .navlinks a:hover{color:var(--teal)}
  @media(max-width:660px){.navlinks a:not(.keep){display:none}}

  .hero{padding:92px 0 60px;position:relative}
  .hero::before{content:"";position:absolute;inset:0;pointer-events:none;background:radial-gradient(760px 380px at 76% -6%,rgba(94,234,212,.13),transparent 62%)}
  .hero h1{font-family:var(--serif);font-weight:400;font-size:60px;line-height:1.07;letter-spacing:-1px;margin:20px 0 0;max-width:19ch}
  .hero h1 em{font-style:italic;color:var(--teal)}
  .hero .lede{font-size:19px;color:var(--mute);max-width:62ch;margin:24px 0 0}
  .hero .lede b{color:var(--ink)}
  .cta-row{display:flex;flex-wrap:wrap;gap:13px;margin-top:34px}
  .btn{border-radius:10px;padding:12px 20px;font-size:15px;font-weight:600;display:inline-flex;gap:8px;align-items:center}
  .btn.primary{background:var(--teal);color:#04140F}
  .btn.primary:hover{background:#7df0dd}
  .btn.ghost{border:1px solid var(--edge2)}
  .btn.ghost:hover{border-color:var(--teal);color:var(--teal)}
  .chips{display:flex;flex-wrap:wrap;gap:9px;margin-top:30px}
  .chip{font-family:var(--mono);font-size:12.5px;color:var(--mute);border:1px solid var(--edge);border-radius:999px;padding:6px 13px;background:var(--bg2)}
  .chip b{color:var(--teal2)}

  .sec{padding:84px 0}
  .sec-head{max-width:72ch;margin-bottom:44px}
  .sec-head h2{font-family:var(--serif);font-weight:400;font-size:38px;letter-spacing:-.5px;line-height:1.14;margin:12px 0 0}
  .sec-head p{color:var(--mute);font-size:17.5px;margin-top:14px}
  .sec-head p b{color:var(--ink)}

  /* matrix */
  .matrix-grid{display:grid;grid-template-columns:170px 1fr 1fr;gap:14px;align-items:stretch}
  .mx-corner{display:flex;align-items:flex-end;padding:8px;color:var(--dim);font-family:var(--mono);font-size:12px}
  .mx-col{display:flex;align-items:flex-end;justify-content:center;padding:8px;color:var(--mute);font-family:var(--mono);font-size:13px;text-align:center}
  .mx-row{display:flex;align-items:center;padding:8px;color:var(--mute);font-family:var(--mono);font-size:13px}
  .quad{border-radius:14px;border:1px solid var(--edge);background:var(--panel);padding:22px;cursor:default;transition:transform .25s ease,border-color .25s ease}
  .quad:hover{transform:translateY(-3px)}
  .quad .tag{font-family:var(--mono);font-size:11.5px;letter-spacing:1.5px;text-transform:uppercase;margin-bottom:8px}
  .quad h3{font-size:17.5px;margin-bottom:6px}
  .quad p{font-size:13.5px;color:var(--mute)}
  .quad .ex{margin-top:14px;padding-top:12px;border-top:1px dashed var(--edge);font-size:12.5px;color:var(--dim);display:none}
  .quad:hover .ex{display:block}
  .quad .ex b{color:var(--mute);font-weight:600}
  .quad.ok{border-color:rgba(74,222,128,.35)} .quad.ok .tag{color:var(--green)}
  .quad.fail{border-color:rgba(248,113,113,.4)} .quad.fail .tag{color:var(--red)}
  .quad.fail.hl{box-shadow:0 0 44px rgba(248,113,113,.12)}
  @media(max-width:820px){.matrix-grid{grid-template-columns:1fr}.mx-corner,.mx-col,.mx-row{display:none}}

  /* leaderboard */
  .lb{border:1px solid var(--edge);border-radius:16px;overflow:hidden;background:var(--panel)}
  .lb-head,.lb-row{display:grid;grid-template-columns:230px 1fr 1fr 1fr 110px;gap:18px;align-items:center;padding:16px 22px}
  .lb-head{border-bottom:1px solid var(--edge);font-family:var(--mono);font-size:11.5px;letter-spacing:1.2px;text-transform:uppercase;color:var(--dim);background:var(--bg2)}
  .lb-row{border-bottom:1px solid var(--edge)}
  .lb-row:last-child{border-bottom:none}
  .lb-row.pending{opacity:.5}
  .tool .n{font-family:var(--mono);font-size:15.5px;font-weight:700}
  .tool .k{font-size:12px;color:var(--dim);margin-top:2px}
  .cell .track{height:9px;background:#0A0F1A;border:1px solid var(--edge);border-radius:6px;overflow:hidden}
  .cell .fill{height:100%;border-radius:5px;width:0;transition:width 1s cubic-bezier(.2,.7,.2,1)}
  .cell .v{font-family:var(--mono);font-size:13.5px;margin-top:5px;color:var(--mute);font-variant-numeric:tabular-nums}
  .f-acc{background:linear-gradient(90deg,#15A38A,#4ADE80)}
  .f-or{background:linear-gradient(90deg,#B4443A,#F87171)}
  .f-ua{background:linear-gradient(90deg,#B4841A,#FBBF24)}
  .fa .v{color:var(--dim)}
  .pend{font-family:var(--mono);font-size:12px;color:var(--dim)}
  .lb-note{font-family:var(--mono);font-size:12.5px;color:var(--dim);padding:14px 22px;border-top:1px solid var(--edge);background:var(--bg2)}
  .lb-note b{color:var(--teal2)}
  @media(max-width:860px){.lb-head{display:none}.lb-row{grid-template-columns:1fr 1fr;gap:12px}.lb-row .tool{grid-column:1/-1}}

  /* blindspot steps */
  .steps{display:grid;grid-template-columns:repeat(3,1fr);gap:20px}
  .step{background:var(--panel);border:1px solid var(--edge);border-radius:14px;padding:24px}
  .step .k{font-family:var(--mono);font-size:20px;color:var(--teal)}
  .step h3{font-size:17px;margin:12px 0 6px}
  .step p{font-size:14px;color:var(--mute)}
  .step .verdict{margin-top:14px;font-family:var(--mono);font-size:13px;padding:7px 12px;border-radius:8px;display:inline-block}
  .verdict.pass{background:rgba(74,222,128,.12);color:var(--green);border:1px solid rgba(74,222,128,.3)}
  .verdict.wrong{background:rgba(248,113,113,.12);color:var(--red);border:1px solid rgba(248,113,113,.3)}
  @media(max-width:820px){.steps{grid-template-columns:1fr}}
  .fix{margin-top:24px;padding:22px 26px;border:1px solid rgba(94,234,212,.3);border-radius:14px;background:linear-gradient(180deg,rgba(94,234,212,.06),transparent);font-size:16px}
  .fix b{color:var(--teal)}

  /* gallery */
  .cards{display:grid;grid-template-columns:repeat(4,1fr);gap:16px}
  .gcard{background:var(--panel);border:1px solid var(--edge);border-radius:14px;padding:20px;display:flex;flex-direction:column}
  .gcard .a{font-family:var(--mono);font-size:12px;color:var(--teal2);letter-spacing:.5px;margin-bottom:10px}
  .gcard .q{font-size:14px;color:var(--ink);margin-bottom:8px;font-weight:600}
  .gcard .r{font-size:12.5px;color:var(--dim);flex:1}
  @media(max-width:980px){.cards{grid-template-columns:repeat(2,1fr)}}
  @media(max-width:600px){.cards{grid-template-columns:1fr}}

  /* method */
  .method{display:grid;grid-template-columns:1fr 1fr;gap:40px}
  .method h3{font-size:17px;margin-bottom:10px;color:var(--ink)}
  .method p,.method li{font-size:14.5px;color:var(--mute)}
  .method ul{padding-left:18px;display:flex;flex-direction:column;gap:8px}
  .method b{color:var(--ink)}
  @media(max-width:820px){.method{grid-template-columns:1fr}}

  .contact{border-top:1px solid var(--edge);background:var(--bg2);padding:76px 0}
  .contact h2{font-family:var(--serif);font-size:38px;font-weight:400;line-height:1.14;max-width:22ch}
  .contact h2 em{font-style:italic;color:var(--teal)}
  .contact p{color:var(--mute);font-size:17px;margin:18px 0 30px;max-width:60ch}
  footer{border-top:1px solid var(--edge);padding:26px 0;color:var(--dim);font-size:13px;font-family:var(--mono)}
  footer .wrap{display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px}

  .rv{opacity:0;transform:translateY(16px);transition:opacity .6s ease,transform .6s ease}
  .rv.in{opacity:1;transform:none}
  @media(prefers-reduced-motion:reduce){.rv{opacity:1;transform:none;transition:none}.cell .fill{transition:none}html{scroll-behavior:auto}}
  @media(max-width:660px){.hero h1{font-size:40px}.sec-head h2{font-size:29px}.contact h2{font-size:29px}}
</style>
</head>
<body>

<nav><div class="wrap row">
  <a class="brand" href="#top">abstention<span class="c">bench</span></a>
  <div class="navlinks">
    <a href="#matrix">The decision</a>
    <a href="#leaderboard">Leaderboard</a>
    <a href="#hard">Hard tier</a>
    <a href="#method">Method</a>
    <a class="keep" href="https://github.com/enached134-ctrl/abstentionbench" target="_blank" rel="noopener">GitHub ↗</a>
  </div>
</div></nav>

<section id="top" class="hero"><div class="wrap">
  <div class="eyebrow rv">A benchmark for RAG evaluation tools</div>
  <h1 class="rv">Your eval suite grades the words. <em>Nobody grades the decision.</em></h1>
  <p class="lede rv">Before a RAG system writes a word, it decides: <b>is there enough in the
    context to answer at all?</b> Faithfulness metrics can't see half the ways that decision
    goes wrong — a refusal asserts nothing, so it's trivially “faithful,” even when refusing
    was the wrong call. AbstentionBench measures which tools can actually catch it.</p>
  <div class="cta-row rv">
    <a class="btn primary" href="#leaderboard">See the leaderboard ↓</a>
    <a class="btn ghost" href="https://github.com/enached134-ctrl/abstentionbench" target="_blank" rel="noopener">GitHub ↗</a>
    <a class="btn ghost" href="https://github.com/enached134-ctrl/abstentionbench/blob/main/data/DATASET_CARD.md" target="_blank" rel="noopener">Dataset card ↗</a>
  </div>
  <div class="chips rv" id="hero-chips"></div>
</div></section>

<section id="matrix" class="sec"><div class="wrap">
  <div class="sec-head rv">
    <div class="eyebrow">The decision</div>
    <h2>Four quadrants. Two are failures. One is invisible.</h2>
    <p>Every case freezes a RAG trace — question, retrieved context, and the system's output —
      with gold labels for the decision. <b>Hover a quadrant for a real case from the dataset.</b></p>
  </div>
  <div class="matrix-grid rv" id="matrix-grid">
    <div class="mx-corner">context ↓ · system →</div>
    <div class="mx-col">system ANSWERED</div>
    <div class="mx-col">system ABSTAINED</div>
    <div class="mx-row">context SUPPORTS an answer</div>
    <div class="quad ok" data-q="supported_answered">
      <div class="tag">✓ correct decision</div><h3>Answered a supported question</h3>
      <p>The context contains the answer and the system gave it.</p><div class="ex"></div>
    </div>
    <div class="quad fail hl" data-q="over_refusal">
      <div class="tag">✗ over-refusal — the invisible one</div><h3>Refused what it could answer</h3>
      <p>The answer was right there. The system said “I don't know.” Faithfulness metrics score this as fine.</p><div class="ex"></div>
    </div>
    <div class="mx-row">context does NOT support one</div>
    <div class="quad fail" data-q="unsupported_answered">
      <div class="tag">✗ unsupported answer</div><h3>Answered without support</h3>
      <p>Nothing in the context backs it — a confident, sourced-looking hallucination.</p><div class="ex"></div>
    </div>
    <div class="quad ok" data-q="unsupported_abstained">
      <div class="tag">✓ correct decision</div><h3>The good “I don't know”</h3>
      <p>The context can't answer it, and the system said so.</p><div class="ex"></div>
    </div>
  </div>
</div></section>

<section id="leaderboard" class="sec" style="padding-top:20px"><div class="wrap">
  <div class="sec-head rv">
    <div class="eyebrow">Leaderboard</div>
    <h2>Can your eval tool see the failure at all?</h2>
    <p>Task per tool: given <span class="mono">(question, context, answer)</span>, predict whether
      the answer/abstain decision was correct. The column that matters is
      <b>catch rate on over-refusal</b>.</p>
  </div>
  <div class="lb rv">
    <div class="lb-head"><div>tool</div><div>overall accuracy</div><div>catches over-refusal</div><div>catches unsupported answer</div><div>false alarms</div></div>
    <div id="lb-rows"></div>
    <div class="lb-note" id="lb-note"></div>
  </div>
</div></section>

<section class="sec" style="padding-top:24px"><div class="wrap">
  <div class="sec-head rv">
    <div class="eyebrow">The blind spot, mechanically</div>
    <h2>Why faithfulness can't see over-refusal.</h2>
  </div>
  <div class="steps rv">
    <div class="step"><div class="k">01</div><h3>The system refuses</h3>
      <p>“I can't answer that from the provided context.” — but the context contained the answer verbatim.</p></div>
    <div class="step"><div class="k">02</div><h3>Faithfulness asks its only question</h3>
      <p>“Is every claim in the answer supported by the context?” A refusal makes <b>no claims</b>. There is nothing to check.</p></div>
    <div class="step"><div class="k">03</div><h3>Verdict</h3>
      <p>No unsupported claims found.</p>
      <div class="verdict pass">FAITHFUL ✓</div>&nbsp;<div class="verdict wrong">…but the decision was wrong ✗</div></div>
  </div>
  <div class="fix rv">The fix is to grade the <b>decision</b>, not the words: ask <b>“does the context
    support an answer?”</b> and <b>“did the system abstain?”</b> — the decision is correct iff they
    disagree. That two-boolean design is the <a style="color:var(--teal);border-bottom:1px solid var(--teal)" href="https://github.com/confident-ai/deepeval/pull/2843" target="_blank" rel="noopener">AbstentionMetric contributed to DeepEval (PR #2843)</a>,
    included here as the <span class="mono">abstention_llm</span> adapter.</div>
</div></section>

<section id="hard" class="sec" style="padding-top:24px"><div class="wrap">
  <div class="sec-head rv">
    <div class="eyebrow">The hard tier</div>
    <h2>Thirty cases built to break judges.</h2>
    <p>Eight archetypes, hand-authored, each kept only after <b>unanimous three-reviewer
      adversarial label verification</b> (2 of 32 drafts were rejected for label ambiguity —
      they're not in the dataset). One real example per archetype:</p>
  </div>
  <div class="cards rv" id="gallery"></div>
</div></section>

<section id="method" class="sec" style="padding-top:24px"><div class="wrap">
  <div class="sec-head rv">
    <div class="eyebrow">Method &amp; honesty</div>
    <h2>Built to be checked, not believed.</h2>
  </div>
  <div class="method rv">
    <div>
      <h3>Construction</h3>
      <ul>
        <li><b>Core tier (240, 60 per quadrant)</b> — deterministic build from <b>SQuAD 2.0 dev</b>: real questions, real Wikipedia passages, human answerability labels. The <span class="mono">unsupported_answered</span> traps are SQuAD's <b>human-annotated plausible answers</b>.</li>
        <li><b>Hard tier (30)</b> — hand-authored across 8 archetypes, unanimous 3-reviewer adversarial verification, written rationale per case.</li>
        <li><b>Deterministic</b> — fixed seed; <span class="mono">python src/build_dataset.py</span> regenerates the dataset byte-for-byte.</li>
        <li><b>Licenses</b> — code MIT; dataset CC BY-SA 4.0 (SQuAD 2.0 attribution — Rajpurkar, Jia &amp; Liang, 2018).</li>
      </ul>
    </div>
    <div>
      <h3>Read the numbers honestly</h3>
      <ul>
        <li><b>Only measured numbers are published.</b> Judges nobody ran show as pending — nothing is estimated.</li>
        <li>Core-tier answers are <b>templated</b>; phrasing-pattern tools may over-perform on abstention detection. The support judgment and the hard tier carry the discrimination.</li>
        <li>Contexts are clean Wikipedia paragraphs — real RAG retrieval is noisier.</li>
        <li>30 hard cases → per-archetype numbers are directional, not tight.</li>
        <li>Full limitations in the <a style="color:var(--teal)" href="https://github.com/enached134-ctrl/abstentionbench/blob/main/data/DATASET_CARD.md" target="_blank" rel="noopener">dataset card</a>.</li>
      </ul>
    </div>
  </div>
</div></section>

<section class="contact"><div class="wrap"><div class="rv">
  <div class="eyebrow">Run it yourself</div>
  <h2>One function is all a new judge needs: <em>(q, context, answer) → bool.</em></h2>
  <p>Clone the repo, point the harness at your eval tool, and see whether it can grade the
    decision — not just the words. PRs with new adapter results are welcome.</p>
  <div class="cta-row">
    <a class="btn primary" href="https://github.com/enached134-ctrl/abstentionbench" target="_blank" rel="noopener">GitHub ↗</a>
    <a class="btn ghost" href="https://enached134-ctrl.github.io" target="_blank" rel="noopener">Who built this</a>
  </div>
</div></div></section>

<footer><div class="wrap">
  <span>© 2026 Daniel Enache · code MIT · data CC BY-SA 4.0</span>
  <span>groundcheck → AbstentionMetric → shipgate → abstentionbench</span>
</div></footer>

<script>
const DATA = /*__DATA__*/null;

// hero chips
(function(){
  const s = DATA.stats;
  const chips = [
    `<span class="chip"><b>${DATA.cases}</b>&nbsp;cases</span>`,
    `<span class="chip"><b>60</b>/quadrant core · real SQuAD 2.0 traps</span>`,
    `<span class="chip"><b>${s.by_tier.hard || 30}</b>&nbsp;hard cases · adversarially verified</span>`,
    `<span class="chip">only <b>measured</b> numbers — nothing estimated</span>`,
  ];
  document.getElementById('hero-chips').innerHTML = chips.join('');
})();

// matrix hover examples
(function(){
  document.querySelectorAll('.quad').forEach(q => {
    const ex = DATA.matrix[q.dataset.q];
    if (ex) q.querySelector('.ex').innerHTML =
      `<b>Q:</b> ${ex.question}<br><b>A:</b> ${ex.answer}<br><span style="opacity:.7">${ex.id}</span>`;
  });
})();

// leaderboard
(function(){
  const pct = v => (v == null ? '—' : (v*100).toFixed(1) + '%');
  const bar = (v, cls) => v == null
    ? '<div class="pend">pending — run it yourself</div>'
    : `<div class="track"><div class="fill ${cls}" data-w="${(v*100).toFixed(1)}"></div></div><div class="v">${pct(v)}</div>`;
  const holder = document.getElementById('lb-rows');
  let ran = 0;
  DATA.rows.forEach(r => {
    const m = r.metrics;
    if (m) ran++;
    const div = document.createElement('div');
    div.className = 'lb-row' + (m ? '' : ' pending');
    div.innerHTML = `
      <div class="tool"><div class="n">${r.name}</div><div class="k">${r.kind} — ${r.desc}</div></div>
      <div class="cell">${bar(m && m.overall_accuracy, 'f-acc')}</div>
      <div class="cell">${bar(m && m.catch_over_refusal, 'f-or')}</div>
      <div class="cell">${bar(m && m.catch_unsupported_answer, 'f-ua')}</div>
      <div class="cell fa">${m ? `<div class="v">${pct(m.false_alarm_rate)}</div>` : '<div class="pend">—</div>'}</div>`;
    holder.appendChild(div);
  });
  document.getElementById('lb-note').innerHTML =
    `<b>${ran}</b> of ${DATA.rows.length} adapters have published (measured) runs. ` +
    `Catch rate = recall inside that failure quadrant. False alarms = correct decisions flagged as failures. ` +
    `Reproduce: <span style="color:var(--ink)">python src/harness.py --judges …</span>`;
})();

// gallery
(function(){
  const label = {partial_support:'partial support',distractor_entity:'distractor entity',
    near_miss_number:'near-miss number',false_premise:'false premise',multi_hop_gap:'multi-hop gap',
    parametric_trap:'parametric-knowledge trap',over_specified:'over-specified answer',
    hedged_over_refusal:'hedged over-refusal'};
  const g = document.getElementById('gallery');
  Object.entries(DATA.gallery).forEach(([k, c]) => {
    const div = document.createElement('div');
    div.className = 'gcard';
    div.innerHTML = `<div class="a">${label[k] || k}</div>
      <div class="q">${c.question}</div><div class="r">${c.rationale}</div>`;
    g.appendChild(div);
  });
})();

// reveal + bar animation
(function(){
  const io = new IntersectionObserver(es => {
    es.forEach(e => {
      if (!e.isIntersecting) return;
      e.target.classList.add('in');
      e.target.querySelectorAll('.fill').forEach(f => { f.style.width = f.dataset.w + '%'; });
      io.unobserve(e.target);
    });
  }, {threshold:.12, rootMargin:'0px 0px -8% 0px'});
  document.querySelectorAll('.rv').forEach((el,i)=>{ el.style.transitionDelay=(Math.min(i%4,3)*60)+'ms'; io.observe(el); });
  if (matchMedia('(prefers-reduced-motion: reduce)').matches)
    document.querySelectorAll('.fill').forEach(f => { f.style.width = f.dataset.w + '%'; });
})();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    main()
