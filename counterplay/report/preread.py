"""Leadership pre-read: one page in front, appendix behind.
outputs/preread.md and outputs/preread.html (mermaid diagrams render in the HTML).

python -m counterplay.report.preread
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

import markdown
import yaml

from counterplay import llm
from counterplay.actors.actor import cards
from counterplay.agent import watch
from counterplay.engine.compare import FINDINGS, KPIS, load_runs
from counterplay.engine.round import FIXES, load_moves
from counterplay.report.cascades import mermaid, nice
from counterplay.world.params import PARAMS, assumptions

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs"


def _c() -> dict:
    return json.loads((OUT / "compare.json").read_text(encoding="utf-8"))


def _example(runs: list[dict], pred) -> dict | None:
    for r in runs:
        for a in r["actors"]:
            if pred(a):
                return {**a, "seed": r["seed"]}
    return None


def _fmt(x: float, unit: str) -> str:
    return f"{x:.1f}{unit}" if unit in ("%",) else (f"{x:.2f}" if unit == "€M" else f"{x:.1f}")


def compare_table(main: dict) -> str:
    moves = load_moves()
    ms = [m for m in ("M1", "M2", "M3", "M4") if m in main]
    head = "| | " + " | ".join(f"**{m}** {moves[m]['name']}" for m in ms) + " |"
    sep = "|---" * (len(ms) + 1) + "|"
    rows = [head, sep]
    for key, name, unit in KPIS:
        cells = []
        for m in ms:
            k = main[m]["kpis"][key]
            cells.append(f"**{_fmt(k['median'], unit)}** <small>({_fmt(k['p10'], unit)} to {_fmt(k['p90'], unit)})</small>")
        rows.append(f"| {name} ({unit or '#'}) | " + " | ".join(cells) + " |")
    rows.append("| Findings 1-4 hit (runs) | " + " | ".join(
        f"{sum(main[m]['findings'][f] for f in ('F1','F2','F3','F4'))}/{4*main[m]['n']}" for m in ms) + " |")
    return "\n".join(rows)


async def _verdict(c: dict) -> list[str]:
    m1 = c["main"]["M1"]
    m4 = c["main"].get("M4", m1)
    facts = {
        "move": "Put the €6M 2027 spearhead budget into Southeast Asia (M1)",
        "runs": m1["n"],
        "findings_M1": {FINDINGS[f][0]: f"{n}/{m1['n']} runs" for f, n in m1["findings"].items()},
        "sea_uplift_vs_plan_M1_median_pct": round(m1["kpis"]["sea_uplift_vs_plan_pct"]["median"]),
        "sea_uplift_vs_plan_M4_median_pct": round(m4["kpis"]["sea_uplift_vs_plan_pct"]["median"]),
        "renewal_M1": round(m1["kpis"]["renewal_rate_pct"]["median"]),
        "renewal_M4": round(m4["kpis"]["renewal_rate_pct"]["median"]),
        "tariff_flip": c.get("tariff_flip"),
        "surcharge_math": c["economics"],
        "decision_window": "the December 2026 incentive review; the plan changes only at the start of a fiscal year, so after December it is locked for all of 2027 (incentive_plan_2027.csv: Review)",
        "other_dated_decisions": "Brno temp fitters this week (first order ships 30 Nov); price protection before the Brindlemoor renewal on 4 Dec",
    }
    msgs = [{"role": "system", "content": "You write for a 6-person leadership team. No predictions, no hype. "
                                          "Exactly 3 short lines, each under 30 words, plain text, no bullets."},
            {"role": "user", "content": "Write the verdict of a war-game pre-read. Line 1: what the move is and that "
                                        "the simulation does not predict, it exposes. Line 2: the biggest thing they are not "
                                        "seeing, with the run frequency. Line 3: the one decision with a date that fixes most of it."
                                        f"\nFacts (use only these): {json.dumps(facts, default=str)}"}]
    try:
        t = await llm.acomplete(msgs, model=llm.MODEL_SYNTH, temperature=1, max_tokens=4000, seed=0)
        lines = [x.strip("-• ").strip() for x in t.strip().splitlines() if x.strip()]
        return lines[:3]
    except Exception:  # noqa: BLE001 - offline fallback
        return [
            "Move: €6M spearhead into Southeast Asia. This is not a forecast; it shows what the plan does not see.",
            f"Your own 2027 incentive plan pulls the sales force to the US in {m1['findings']['F1']}/{m1['n']} runs; SEA delivers "
            f"~{facts['sea_uplift_vs_plan_M1_median_pct']}% of its planned uplift.",
            "Decide at the December 2026 incentive review: realign the plan, or the SEA bet runs against its own sales force all of 2027.",
        ]


def build() -> str:
    c = _c()
    main = c["main"]
    m1 = main["M1"]
    m4 = main.get("M4")
    runs_m1 = load_runs("main")
    runs_m1 = [r for r in runs_m1 if r["move"] == "M1"]
    eco = c["economics"]
    verdict = asyncio.run(_verdict(c))
    N = m1["n"]
    md = []
    md += ["# Counterplay pre-read: the €6M spearhead", "",
           "*Vireon leadership team · prepared 2026-11-23 · simulated with Atenos' war-game loop "
           "(move → actors react → world updates → company responds → next round) · "
           f"{N} runs per option × 4 rounds × 14 actors*", ""]
    md += ["## 1 · The move and the verdict", ""] + [f"> {x}" for x in verdict] + [""]

    # ── blind spots
    md += ["## 2 · Top 5 blind spots", ""]
    ex_drift = _example(runs_m1, lambda a: a["actor"] == "sales_director" and a["lever"] == "focus_effort_us")
    ex_team = _example(runs_m1, lambda a: a["actor"] == "regional_sales" and a["lever"] == "chase_na_accelerator")
    ex_cfo = _example(runs_m1, lambda a: a["actor"] == "cfo_finance" and a["lever"] == "ring_fence_budget")
    ex_brno = _example(runs_m1, lambda a: a["actor"] == "brno_plant" and a["lever"] in ("request_temp_fitters", "ask_tampere_help"))
    ex_svc = _example(runs_m1, lambda a: a["actor"] == "service_customers" and a["lever"] == "request_discount_or_lapse")
    ex_pp = _example(runs_m1, lambda a: a["actor"] == "order_customers" and a["lever"] == "demand_price_protection")
    f1 = [d["F1"] for d in m1["details"]]
    f3 = [d["F3"] for d in m1["details"]]
    f2 = [d["F2"] for d in m1["details"]]

    def q(ex):
        if not ex:
            return ""
        return (f"  - *Trace (run {ex['seed']}, round {ex['round']}):* **{ex['actor']} → {ex['lever']}** "
                f"({ex['intensity']:.1f}): “{ex['rationale']}” · evidence `{', '.join(ex['evidence'])}`")

    md += [f"**1. Your 2027 incentive plan works against the SEA bet: {m1['findings']['F1']}/{N} runs.** "
           f"Inside actors choose US-leaning levers {sum(x['n_drift_choices'] for x in f1)} times across {N} runs; "
           f"SEA delivers a median **{m1['kpis']['sea_uplift_vs_plan_pct']['median']:.0f}%** of its planned uplift. "
           "The sales director who wrote the SEA proposal is paid 60% on US growth; the 1.5× accelerator covers only North America; "
           "SEA hires earn nothing for six months; the exec LTI ignores SEA revenue.",
           q(ex_drift), q(ex_team),
           "  - *Evidence:* `incentive_plan_2027.csv` rows *Sales leadership bonus, US entry bonus, New-market accelerator, "
           "Southeast Asia quotas, Southeast Asia new hires, Executive long-term incentive, Review*", ""]
    bw = [x["blind_weeks"] for x in f3 if x["blind_weeks"] is not None]
    bw_med = sorted(bw)[len(bw) // 2] if bw else 5
    md += [f"**2. The Brno tripwire already fired, and leadership's instrument sees it ~{bw_med} weeks late (up to {max(bw) if bw else bw_med}): {m1['findings']['F3']}/{N} runs.** "
           "Weekly data: 372 (9 Nov), 368 (16 Nov), 376 planned (23 Nov) against the 400 tripwire; the decision record still says "
           "“armed, last reading 410”. Leadership's 31-day instrument reads Brno again around 20 Dec, so temporary fitters arrive mid-January, "
           f"while 11 orders (€6.2M) ship from 30 Nov to 26 Mar. When plant overtime briefly lifts hours above 400 on a reading day, a later "
           f"fitter loss stays invisible until the March reading. Late or cancelled orders per run (M1): "
           f"{sorted(x['orders_slipped'] for x in f3)}. Tallgrass sells 8-week lead times.",
           q(ex_brno),
           "  - *Evidence:* `brno_assembly_hours_weekly.csv:2026-11-09/16/23`, `instruments.csv:brno-assembly-hours (every 31 days)`, "
           "`decisions.csv:brno-assembly`, `events_log.csv:2026-05-14`", ""]
    md += [f"**3. Surcharge → price protection → service lapses is one cascade: {m1['findings']['F4']}/{N} runs.** "
           f"Median 2027 US renewal rate **{m1['kpis']['renewal_rate_pct']['median']:.0f}%** (tripwire 90%). Two of the four "
           "price-protection customers (Brindlemoor, Rushholt) have service contracts up on 4 and 20 December. "
           f"And the surcharge is taxed: Harbor Ridge's 23% commission and the 15% duty are charged on it too, so a 12% surcharge only "
           f"lifts the separator margin from {eco['margin_15']:.0f}% to {eco['margin_15_sur12']:.1f}%; getting back to 31% needs "
           f"**{eco['surcharge_to_restore_31']:.0f}%**.",
           q(ex_pp), q(ex_svc),
           "  - *Evidence:* `us_separator_orders_open.csv:price_protection_requested`, `us_service_contract_renewals.csv:2026-Q4`, "
           "`company_profile.csv:Harbor Ridge commercial model`", ""]
    md += [f"**4. The Harbor Ridge rebate is paid from the spearhead's own budget: {m1['findings']['F2']}/{N} runs.** "
           f"Shipping the backlog triggers the 3% growth rebate; median budget left **€{m1['kpis']['budget_left_eur_m']['median']:.2f}M** "
           f"of €6M. Small in M1, larger in every scenario where the US recovers (the US spearhead and a tariff deal). "
           f"The CFO actor flagged and ring-fenced it in {sum(x['cfo_noticed'] for x in f2)}/{N} runs, but only after the first rebate had been drawn; the plan as written still routes it through the growth budget.",
           q(ex_cfo), "  - *Evidence:* `incentive_plan_2027.csv:Distributor rebate`, `harbor_ridge_monthly.csv:quarterly_growth_rebate_eur`", ""]
    tf = c.get("tariff_flip", {})
    mg = tf.get("margin", {})
    md += [f"**5. A 27% tariff-end chance is not a 0% chance, and the deal removes the proposal's main reason for skipping the US.** "
           f"The deal surfaced in {m1['findings']['F6']}/{N} normal runs. Forced into every run (the demo environment scripts a deal for January 2027), "
           f"M1's US equipment margin goes from **{mg.get('M1', {}).get('no_deal', 0):.0f}% to {mg.get('M1', {}).get('deal', 0):.0f}%**: "
           "the premise that the 15% tariff makes the US uncompetitive disappears and the proposal's own revisit rule (duty < 5%) fires. "
           f"Without a pre-agreed contingency, leadership moved €2M to the US in {tf.get('m1_shifted_budget_runs', 0)}/{tf.get('m1_deal_runs', 0)} "
           "runs, but only at the next quarterly review, a quarter after the deal. (In this model the US option out-earns SEA with or without the deal: "
           f"{tf.get('no_deal', {}).get('m2_minus_m1_eur_m_median', 0):+.1f} €M vs {tf.get('deal', {}).get('m2_minus_m1_eur_m_median', 0):+.1f} €M, "
           "mainly because the 2027 incentive plan pays people to sell the US; see section 6.)",
           "  - *Evidence:* `us_tariffs_end_probability_daily.csv:2026-11-23` (27%), `instruments.csv:tariffs-end-probability` (revisit at 70%), README (scripted Jan/Feb 2027)", ""]

    # ── decision points
    md += ["## 3 · Decision points with dates", "",
           "| When | Decide | Owner | If you don't |", "|---|---|---|---|",
           "| **This week** (first order ships 30 Nov) | Approve 2 temporary fitters + overtime for Brno; switch the Brno instrument to weekly | Aino Niemi (COO) | Leadership sees the breach ~20 Dec; fitters productive mid-Jan |",
           "| **Before 4 Dec** (Brindlemoor renewal) | Price protection for the 4 requesting customers, paired with renewals at list | Jonas Lehto (CCO) + Oskari Laine | Price-protection customers are also service customers; renewals slide further below 90% |",
           "| **December 2026 incentive review** | Realign the 2027 plan: accelerator to SEA, SEA hires commissioned from month one, director bonus on group growth, SEA in the LTI | Elina Kallio (CEO) + Sales Director | Plan is locked for all of 2027; the SEA bet runs against its own sales force |",
           "| **Before the 2027 budget release** | Pay the Harbor Ridge rebate from US channel margin, not the growth budget | Mikko Saar (CFO) | Every US recovery quietly shrinks the spearhead |",
           "| **Now, triggered later** | Pre-agree the tariff-deal contingency: drop surcharges, move €2M of unspent spearhead to the US | Leadership team | A January deal forces a rushed re-decision |", ""]

    # ── signals
    rs = watch.evaluate("2026-11-23")
    md += ["## 4 · Signals to watch (Vireon's own instruments, read from the raw data on 2026-11-23)", "",
           "| Instrument | Threshold (revisit) | Data says | Official reading | Gap? |", "|---|---|---|---|---|"]
    inst = {r.instrument_id: r for r in rs}
    import pandas as pd
    ins = pd.read_csv(ROOT / "data" / "vireon" / "instruments.csv").set_index("instrument_id")
    for iid, r in inst.items():
        gap = "**YES**" if r.official_status and r.official_status != r.status else ""
        off = f"{r.official_value:g} ({r.official_status}, {r.official_date})" if r.official_value is not None else "-"
        md.append(f"| {iid} | {ins.loc[iid, 'revisit_when']} | {r.value:g} {r.unit} ({r.status}) {('· ' + r.note) if r.note else ''} | {off} | {gap} |")
    md += ["", "**New instruments the simulation says are missing:**", "",
           "- **Brno US hours, weekly** (not every 31 days); trip at < 400 for one week → pre-agreed playbook (overtime + 2 temps).",
           "- **Lost-on-price, trailing 12 months** (43%) instead of the latest month (30% in October was a one-month dip; November MTD is 42.9%).",
           "- **Effort mix tracker:** share of sales hours and pipeline adds in SEA vs North America, monthly. It is the earliest sign of incentive drift.",
           "- **Growth-budget leakage:** € drawn from the international growth budget by anything other than the spearhead (the Harbor Ridge rebate today).",
           "- **Price-protection × service overlap list:** customers who asked for price protection and whose service contract is due within 90 days.", ""]

    # ── contingencies
    tv = c.get("tariff_variants", {})
    md += ["## 5 · Contingencies (already simulated)", "",
           "| If signal | crosses | Play | Simulated result |", "|---|---|---|---|"]
    if m4:
        md.append(f"| Brno US hours (weekly) | < 400 | Overtime + 2 temp fitters at once | Late/cancelled orders per run: M1 {sorted(x['orders_slipped'] for x in f3)} → M4 {sorted(d['F3']['orders_slipped'] for d in m4['details'])} |")
    if "deal" in tf:
        md.append(f"| Tariff-end probability / duty | > 70% / < 5% | Drop surcharges; move €2M unspent to the US (pre-agreed, no quarter's lag) | M1 US equipment margin {tf['margin']['M1']['no_deal']:.0f}% → {tf['margin']['M1']['deal']:.0f}% with the deal; without a contingency the shift happened in {tf['m1_shifted_budget_runs']}/{tf['m1_deal_runs']} runs |")
    md.append(f"| US service renewals | < 90% | Targeted renewal offer to the price-protection overlap accounts | Renewal median M1 {m1['kpis']['renewal_rate_pct']['median']:.0f}% → M4 {m4['kpis']['renewal_rate_pct']['median']:.0f}% |" if m4 else "")
    if tv:
        cells = []
        for t in ("hold", "surcharge", "us_assembly"):
            if t in tv and tv[t]:
                k = tv[t]["kpis"]
                cells.append(f"{t}: margin {k['us_equipment_margin_pct']['median']:.1f}%, renewals {k['renewal_rate_pct']['median']:.0f}%, growth {k['revenue_growth_pct']['median']:.2f}%")
        md.append(f"| The open tariff response (sub-move inside M1) | now | hold / 12% surcharge / US final assembly | {' · '.join(cells)} |")
    md.append("")

    # ── compare
    md += ["## 6 · Compare the options (median, P10 to P90 over runs)", "", compare_table(main), "",
           "*Read with care:* the US option (M2) earns more 2027 revenue than SEA as proposed (M1) and than the fixed SEA plan (M4). "
           "That held in all 16 assumption settings we tested (notes/robustness.md). The reason is the finding: under the 2027 plan as "
           "drafted the organisation is built to sell the US. It is not a recommendation: M2 costs ~3 points of US margin, invests nothing "
           "in the faster-growing market, and 2027 revenue is one criterion among several.", ""]
    md += ["**How to strengthen each option** (fixes for weaknesses found in ≥ half the runs):", ""]
    moves = load_moves()
    for m, lst in c["strengtheners"].items():
        if m == "M4":
            continue
        items = "; ".join(f"{x['title']} ({x['runs']}) → *{x['fix_text']}*" for x in lst) or "no frequent weakness"
        md.append(f"- **{m} {moves[m]['name']}:** {items}")
    if m4:
        md += ["", f"**M4 = M1 + the simulator's fixes, re-simulated:** {', '.join(moves['M4'].get('fixes', []))}. "
               f"SEA uplift vs plan {m1['kpis']['sea_uplift_vs_plan_pct']['median']:.0f}% → {m4['kpis']['sea_uplift_vs_plan_pct']['median']:.0f}%, "
               f"growth {m1['kpis']['revenue_growth_pct']['median']:.2f}% → {m4['kpis']['revenue_growth_pct']['median']:.2f}%, "
               f"budget left €{m1['kpis']['budget_left_eur_m']['median']:.2f}M → €{m4['kpis']['budget_left_eur_m']['median']:.2f}M."]
    md.append("")

    # ── cascades
    md += ["## 7 · The three most frequent severe cascades (M1)", ""]
    picked = []
    for cc in m1["cascades"]:
        ch = cc["chain"]
        if any(ch[:len(p)] == p or p[:len(ch)] == ch or ch[:3] == p[:3] for p in picked):
            continue
        picked.append(ch)
        if len(picked) == 3:
            break
    for i, cc in enumerate([c for c in m1["cascades"] if c["chain"] in picked], 1):
        md += [f"**{i}. {' → '.join(nice(x) for x in cc['chain'])}**: {cc['runs']}/{N} runs", "",
               "```mermaid", mermaid(cc["chain"]), "```", ""]

    # ── ablation
    ab = c.get("ablation")
    if ab and ab.get("outside_only"):
        o, b = ab["outside_only"], ab["outside_inside"]
        md += ["## 8 · Ablation: what you see if you only war-game the outside", "",
               "Outside-only = the 9 outside actors, with the company's own side taken from its official dashboard "
               "(Brno at the 410 reading, the growth budget as a clean €6M, no incentive plan in play).", "",
               "| Finding | Outside only | Outside + inside |", "|---|---|---|"]
        for f in ("F1", "F2", "F3", "F4", "F6"):
            md.append(f"| {FINDINGS[f][0]} | {o['findings'][f]}/{o['n']} | {b['findings'][f]}/{b['n']} |")
        md += ["", f"Outside-only median SEA uplift: {o['kpis']['sea_uplift_vs_plan_pct']['median']:.0f}% of plan (vs "
               f"{b['kpis']['sea_uplift_vs_plan_pct']['median']:.0f}% with the inside simulated). The outside-only view tells the "
               "leadership team the plan works as written. Findings 1-3 only exist because the inside is simulated.", ""]

    # ── appendix
    md += ["---", "## Appendix", "", "### A. Actor cards (every incentive cites a data row)", ""]
    for cid, card in cards().items():
        md.append(f"**{cid}** ({card['side']}): {card['who']}. Levers: `{', '.join(card['levers'])}`")
        for x in card["incentives"]:
            md.append(f"  - {x['text']} · `{x['evidence']}`")
    md += ["", "### B. Assumptions the data does not pin down (flagged)", "", "| Parameter | Value | Basis |", "|---|---|---|"]
    for k, p in assumptions():
        md.append(f"| {k} | {p.value:g} | {p.basis} |")
    md += ["| scripted tariff events | 2027-01-15 deal, 2027-02-01 end | README says Jan/Feb 2027; days assumed |", ""]
    md += ["### C. Data-derived parameters", "", "| Parameter | Value | Basis |", "|---|---|---|"]
    for k, p in PARAMS.items():
        if not p.assumption:
            md.append(f"| {k} | {p.value:g} | {p.basis} |")
    ledger = json.loads((OUT / "llm_cost.json").read_text()) if (OUT / "llm_cost.json").exists() else {}
    calls = sum(s["actor_calls"] for s in main.values())
    rej = sum(s["rejections"] for s in main.values())
    rb = OUT / "robustness.json"
    if rb.exists():
        R = json.loads(rb.read_text(encoding="utf-8"))
        cm, io = R.get("cross_model"), R.get("incentives_only")
        md += ["", "### D. Robustness (notes/robustness.md)", "",
               f"- **Assumptions:** findings 1, 2, 4 hold in all {len(R['sensitivity']['sweep'])} settings (each flagged assumption at -50% / +50%, "
               "same actor decisions); M4 beats M1 in all of them."]
        if cm:
            md.append(f"- **Another vendor's model** ({cm['model']}): findings 1-4 in {cm['findings']['F1']}/{cm['n']}, "
                      f"{cm['findings']['F2']}/{cm['n']}, {cm['findings']['F3']}/{cm['n']}, {cm['findings']['F4']}/{cm['n']} runs; SEA uplift "
                      f"{cm['sea_uplift_median']:.0f}% of plan (Haiku: {cm['haiku_sea_uplift_median']:.0f}%).")
        if io:
            md.append(f"- **Counterfactual:** change only the incentive plan and SEA uplift rises to {io['sea_uplift_median']:.0f}% of plan; "
                      "inside actors switch to championing SEA. The drift is caused by the plan, not by the model.")
    md += ["", "### E. Reproducibility", "",
           f"- Actor model `{llm.MODEL_ACTOR}`, synthesis model `{llm.MODEL_SYNTH}` via OpenRouter; temperature 0.8 for actors; "
           "seeds 1..N; surprises use common random numbers across options.",
           f"- {calls} actor decisions in the main comparison; {rej} outputs rejected (wrong lever or missing evidence) and retried, "
           "then defaulted to do_nothing.",
           f"- Every LLM call cached on disk by hash(model, messages, seed); total LLM spend so far "
           f"${ledger.get('total_usd', 0):.2f} over {ledger.get('calls', 0)} calls.",
           "- Economics are deterministic Python (`counterplay/world/economics.py`); tests reproduce 31% → 18% and the README totals."]
    return "\n".join(md)


HTML = """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Counterplay pre-read: Vireon spearhead</title>
<style>
body{font:15px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;color:#1a1a1a}
h1{font-size:1.7rem;margin-bottom:.2rem}h2{border-bottom:2px solid #e5e5e5;padding-bottom:.2rem;margin-top:2rem}
blockquote{border-left:4px solid #b4232c;margin:0;padding:.2rem 1rem;background:#fbf3f3;font-weight:500}
table{border-collapse:collapse;width:100%;font-size:13px;margin:.5rem 0}td,th{border:1px solid #ddd;padding:5px 7px;vertical-align:top}
th{background:#f5f5f5;text-align:left}code{background:#f2f2f2;padding:1px 4px;border-radius:3px;font-size:12px}
small{color:#666}.mermaid{margin:1rem 0}
@media (prefers-color-scheme: dark){body{background:#151515;color:#e8e8e8}th{background:#262626}td,th{border-color:#333}
code{background:#262626}blockquote{background:#2a1818}}
</style>
<script type="module">import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs';mermaid.initialize({startOnLoad:true});</script>
</head><body>%s</body></html>"""


def render() -> None:
    md = build()
    (OUT / "preread.md").write_text(md, encoding="utf-8")
    html = markdown.markdown(md, extensions=["tables", "fenced_code"])
    html = html.replace('<pre><code class="language-mermaid">', '<pre class="mermaid">').replace("</code></pre>", "</pre>")
    (OUT / "preread.html").write_text(HTML.replace("%s", html, 1), encoding="utf-8")
    print(f"wrote {OUT/'preread.md'} and {OUT/'preread.html'}")


if __name__ == "__main__":
    render()
