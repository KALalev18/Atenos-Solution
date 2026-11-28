# Counterplay

**Counterplay plays your move against the world, and against your own company, before you spend the money.**

Atenos challenge, PromptHack 05: *"See the response before you move."* Also entered for **Best use of Maritime**.

---

## 1. The finding first

The Vireon sales director proposes putting the whole €6M 2027 spearhead budget into Southeast Asia. We ran that move through Counterplay. The headline is not a forecast. It is a contradiction nobody in the case had connected:

> **Vireon's own 2027 incentive plan pulls the sales force away from the Southeast Asia bet in 6 of 6 simulated runs. SEA delivers a median 47% of its planned uplift.**

Nobody told the actors this. It emerged because each inside actor is grounded in its own rows of `incentive_plan_2027.csv`:

```
R2  sales_director  -> focus_effort_us (0.6)
    "My 60% bonus depends on US bookings via Harbor Ridge ... Concentrating effort on retaining
     and growing US accounts protects my payout and the exec vesting case."
    evidence: incentive_plan_2027.csv:Sales leadership bonus, harbor_ridge_monthly.csv:volume_growth_yoy_pct

R1  regional_sales  -> chase_na_accelerator (0.8)
    "My commission accelerator pays 1.5x only on North American bookings, and SEA has flat quotas
     with no accelerator."
    evidence: incentive_plan_2027.csv:New-market accelerator, incentive_plan_2027.csv:Southeast Asia quotas

Cascade (4/6 runs): MOVE €6M -> SEA  →  sales director focuses on the US  →  SEA uplift below plan (avg -€3.2M)
```

The sales director who wrote the SEA proposal is paid **60% on US bookings growth**, plus a one-time bonus for **opening a US sales office**. The 1.5× accelerator covers **only North America**. New SEA hires earn **no commission for six months**. The executive long-term incentive vests on the **Americas reaching 25% of revenue; SEA revenue does not count**. The plan is "reviewed each December; changed only at the start of a fiscal year", so the decision window is **the December 2026 review, or the SEA bet runs against its own sales force for all of 2027.**

When we re-simulate with the fixes (M4), SEA uplift goes from **47% to 80% of plan**.

**Ablation:** war-game only the outside, taking the company's own side from its official dashboard. The incentive finding, the budget leak and the Brno blind spot all disappear (0/6 runs), and SEA "delivers" 80% of plan. **The outside-only view tells leadership the plan works.** Simulating the inside is what exposes it.

## 2. What else it found (all 6 planted problems, plus 2 nobody planted)

| # | Blind spot | Runs (M1) | Evidence rows |
|---|---|---|---|
| 1 | Incentive plan works against the SEA bet | **6/6** | `incentive_plan_2027.csv` (7 rows) |
| 2 | Harbor Ridge 3% rebate is paid from the same growth budget as the spearhead | **5/6** | `incentive_plan_2027.csv:Distributor rebate`, `harbor_ridge_monthly.csv` |
| 3 | Brno tripwire already fired (372, 368, 376 < 400) while the decision record says "armed, last reading 410". The 31-day instrument sees it ~5 weeks late (up to 19) | **6/6** | `brno_assembly_hours_weekly.csv`, `instruments.csv`, `decisions.csv` |
| 4 | Surcharge → price protection → service lapses is one cascade. 2 of the 4 price-protection customers have service renewals due on 4 and 20 Dec. Median 2027 renewal rate 79% (tripwire 90%) | **6/6** | `us_separator_orders_open.csv`, `us_service_contract_renewals.csv` |
| 5 | October's "lost on price = 30%" is a one-month dip; trailing 12 months is 43%, November 42.9% | instrument audit | `us_lost_deals_price_share_monthly.csv` |
| 6 | Tariff-end chance is 27%, but the scripted deal lifts M1's US equipment margin **22% → 39%** and removes the proposal's main reason for skipping the US | 1/6 natural; forced in a stress test | `us_tariffs_end_probability_daily.csv`, README |
| + | **The surcharge is taxed.** Commission (23%) and duty (15%) are charged on the surcharged invoice, so a 12% surcharge lifts the separator margin only from 18% to 24.7%; restoring 31% needs **26%** | deterministic | `company_profile.csv`, `us_equipment_margin_monthly.csv` |
| + | **Brno is short even before the next fitter leaves.** 8,120 planned hours for 11 orders by 26 Mar, with two Christmas weeks at 57% capacity | deterministic | `us_separator_orders_open.csv`, `brno_assembly_hours_weekly.csv` |

Every one of these is also asserted from the raw data in `tests/test_planted_findings.py` (11 tests).

## 3. How it works: Atenos' six steps, one module each

```
 1 CHOOSE MOVE ──▶ 2 ACTORS REACT ──▶ 3 UPDATE WORLD ──▶ 4 COMPANY RESPONDS ──▶ 5 NEXT ROUND ─┐
 engine/round.py   actors/actor.py    world/economics.py  engine/company.py     engine/surprises.py
 apply_move()      14 LLM actors,     deterministic:      options from a fixed   seeded surprise deck
 moves.yaml        one lever each,    margin (DDP, duty   menu, triggered only   (tariff deal, fitter
                   evidence-cited     on list, 23% comm.),by what the company's  leaves, FX, rival
                                      Brno week by week,  instruments can see;   move, customer switch,
                                      renewals, rebate,   scored by a 1-round    SEA demand)
                                      budget, SEA uplift  projection             │
        ▲                                                                       │  × 4 quarterly rounds
        └───────────────────────────────────────────────────────────────────────┘
 6 COMPARE  engine/compare.py: N runs per move → P10/median/P90, finding detectors, cascade
            frequencies, ablation, and auto-generated M4 "strengthened" move → re-simulated
```

- **14 actors** (`counterplay/actors/cards/*.yaml`):
  - **Outside:** Harbor Ridge, Tallgrass, Keelson, Bramwell, the SEA rival, the 11 open-order customers (4 asking for price protection, named), US service customers, US trade policy, SEA utilities.
  - **Inside:** the sales director, regional sales teams, the SEA team and new hires, the Brno plant, the CFO and finance.
- **Each card** lists goals, incentives (each citing a data row, validated on load), what the actor can see (partial information) and its lever menu.
- **Moves:**
  - **M1:** SEA as proposed.
  - **M2:** US spearhead (own office, price response, US final assembly forward).
  - **M3:** a €3M / €3M split.
  - **M4:** M1 plus the fixes Counterplay generated from M1's weaknesses.
  - **Tariff sub-move:** the open US pricing decision (hold, surcharge, US final assembly) runs inside each scenario.

## 4. Why it can be trusted

- **Deterministic economics, tested.** `world/economics.py` reproduces the README exactly: separator margin **31.0% → 18.0%** on the €6.2M backlog, a 10-point tariff rise costing **13 points** of margin, October 2026 pump margins, the 2025-Q2 rebate and the **€526.7M** revenue base. 20 tests in total.
- **Actors pick, the model computes.** An actor returns strict JSON (`lever, intensity, rationale ≤40 words, evidence[], confidence, would_change_if`), validated with pydantic. An off-menu lever or a citation that does not exist in the data is rejected and retried once, then defaulted to `do_nothing`. All rejections are logged (14 of 1,344 in the main comparison).
- **Causal trace.** Every state change records `delta ← lever ← actor ← evidence row`, with parent links, so any number in the report can be walked back to the row that caused it.
- **Frequencies, not stories.** The report says "6/6 runs", not "this will happen". Surprises use common random numbers across moves, so options are compared on the same luck.
- **The company only sees what its instruments see.** Leadership reads Brno every 31 days (the 19 Nov reading was missed in the data). Temporary fitters need approval, so the instrument's cadence decides when help arrives. With a weekly instrument, late orders go from [0,1,1,1,2,2] per run to [0,0,0,0,0,0].
- **Assumptions flagged.** Anything the data doesn't pin down (uplift curves, share of work already done in Brno, the days of the scripted tariff events) is marked `assumption=True` and listed in the pre-read appendix.
- **Robustness, tested three ways** ([notes/robustness.md](notes/robustness.md)):
  - **Assumptions.** Every flagged assumption was moved −50% and +50% while replaying the same actor decisions. Findings 1, 2 and 4 hold in all 16 settings, and M4 beats M1 in all 16.
  - **Another vendor's model.** openai/gpt-5.4-nano reproduces findings 1–4 in 3/3, 2/3, 3/3 and 3/3 runs. Its sales force drifts even harder: SEA reaches 16% of plan.
  - **Counterfactual.** Change *only* the incentive plan and the inside actors switch to championing SEA; uplift rises from 47% to 78% of plan. The drift is caused by the plan's rows, not by the model.

## 5. Results on Vireon (6 runs per option, 4 rounds, 14 actors; median, P10–P90)

| | M1 SEA as proposed | M2 US spearhead | M3 Split 3/3 | **M4 SEA + fixes** |
|---|---|---|---|---|
| Revenue growth 2027 | 2.45% (2.3–2.8) | 3.58% (3.3–3.9) | 2.52% (2.4–3.1) | **2.84% (2.8–3.2)** |
| US equipment margin | 22.3% | 19.0% | 22.3% | 22.1% |
| Open US orders late (of 11) | 1 (0.5–2) | 1 (0.5–2) | 1 (0.5–1) | **0 (0–0)** |
| US service renewals 2027 | 79% | 83% | 79% | **83%** |
| Spearhead budget left | €5.92M | €6.00M (5.4–6.0) | €5.67M | **€6.00M** |
| SEA uplift vs plan | 47% (38–59) | n/a | 33% (25–48) | **80% (77–84)** |
| Findings 1–4 hit | 23/24 | 8/24 | 22/24 | **2/24** |

- **How to read M2.** The US option earns the most 2027 revenue: more than SEA as proposed, and more than the fixed SEA plan. That held in all 16 assumption settings (+€2.6M to +€9.7M over M1). The reason *is* the finding: under the 2027 plan as drafted, the organisation is built to sell the US. We show it rather than recommend it. M2 costs about 3 points of US margin, invests nothing in the faster-growing market, leaves the Brno risk untouched, and 2027 revenue is only one criterion.
- **M4 fixes** (generated from M1's most frequent weaknesses, then re-simulated):
  1. Realign the 2027 incentive plan at the December review.
  2. Pay the Harbor Ridge rebate from channel margin, not the growth budget.
  3. Read Brno hours weekly, with a pre-agreed overtime and temporary-fitter playbook.
  4. Grant price protection to the 4 requesting customers, paired with service renewals.
  5. Pre-agree a tariff-deal contingency.

**Decision points with dates** (from the pre-read):

| When | Decide | Owner |
|---|---|---|
| This week (first order ships 30 Nov) | Approve 2 temp fitters + overtime; switch the Brno instrument to weekly | Aino Niemi, COO |
| Before 4 Dec (Brindlemoor renewal) | Price protection for the 4 customers, paired with renewals at list | Jonas Lehto, CCO + Oskari Laine |
| **December 2026 incentive review** | **Realign the 2027 plan, or it is locked for 2027** | Elina Kallio, CEO + Sales Director |
| Before the 2027 budget release | Move the rebate out of the growth budget | Mikko Saar, CFO |
| Now, triggered later | Tariff-deal contingency: drop surcharges, move €2M to the US | Leadership team |

**Signals to watch** are mapped onto Vireon's own `instruments.csv`, plus five new ones the simulation says are missing:
- weekly Brno hours;
- trailing-12-month lost-on-price;
- a SEA vs North America effort-mix tracker;
- growth-budget leakage;
- a price-protection × service-renewal overlap list.

**The full leadership pre-read** is in `outputs/preread.html`. It covers the verdict, top 5 blind spots with traces, decision points, signals, contingencies, the comparison table, mermaid cascade diagrams, the ablation and an appendix with every actor card and assumption.

## 6. How a leadership team uses it

1. **Before meeting 1:** the sales director submits the proposal. Counterplay runs overnight and sends the one-page pre-read.
2. **In the meeting:** the CFO types in Telegram (@atenos_hackathon_bot): *"what if we add an 8% surcharge instead of 12%?"* Within seconds Counterplay replies with two answers:
   - **the margin maths:** separator margin 24.7% → 22.6%;
   - **an exact, paired delta:** the 6 saved runs replayed with the same actor behaviour under the new surcharge give revenue +€0.14M and US margin −0.46 points, with nothing else changing.

   About a minute later a fresh behavioural re-simulation follows, compared seed-by-seed. Any delta whose sign differs across runs is labelled *noise*, so a leader never acts on run-to-run noise.
3. **Meeting 2:** pick between M1–M4 using the comparison table, and assign owners to the dated decision points.
4. **After the decision, always on:** Counterplay watches the instruments and re-runs when a tripwire fires. That is the Maritime part.

## 7. Always on, on Maritime

**Maritime note:** Counterplay is a Docker agent on Maritime with:
- a persistent disk (`/data`: watch state, replay clock, chat jobs, LLM cache);
- a daily cron trigger ("daily watch");
- a webhook trigger for newly pushed data;
- a Telegram channel for the leadership team.

It sleeps between events and wakes on the next message. It is deployed and tested: a daily 07:00 Helsinki cron, a webhook, and Telegram @atenos_hackathon_bot (`replay start 2026-11-01`, then `next` jumps to each alert; `what if …`, `results`). A strategy simulation stops being a one-off workshop and becomes a standing watch over the assumptions a decision rests on.

- **Contract:** `GET /health` and `POST /chat` on `$PORT` (`counterplay/agent/server.py`, standard library only), replying within Maritime's 30-second limit. Long simulations run in the background, and `results` fetches them.
- **Daily watch** (`agent/watch.py`):
  - reads the latest row of every instrument's raw data file;
  - evaluates the holding / weakened / not-holding bands from `instruments.csv`;
  - compares against the **official** reading;
  - raises *status change*, *blind spot* and *deadline* alerts;
  - attaches the re-simulated consequence of each alert.
- **Replay demo** (`agent/replay.py`, `make replay`): a fake clock runs from 2026-11-01 and feeds rows as if live, plus the scripted Jan/Feb 2027 tariff events. The agent:
  - flags the **Brno breach on 9 Nov**, which the official instrument (still 410) missed;
  - flags the **lost-on-price misreading on 23 Nov**;
  - opens the **December incentive-review deadline on 1 Dec**;
  - on **15 Jan**, reports the **tariff deal**: "US equipment margin under the SEA plan 22% → 39%. The proposal's premise is gone and its own revisit rule fires."

Demo video: *(link)*

## 8. Limits and what we'd do next

- **Mock data.** All Vireon data is fictional except the ECB FX series.
- **LLM actors have biases.** We report frequencies over seeded runs, never single stories. 6 runs per option is enough to see which findings recur, not enough for tight intervals: P10–P90 bands are shown, and `--runs 8` is one flag away.
- **Some judgment calls are assumptions** (SEA and US uplift curves, Brno work already done, scripted event days). They are listed in the appendix and stress-tested at −50%/+50%. The findings and the ranking survive. The *size* of the gaps moves, and so does whether the weekly Brno instrument alone prevents late orders: it doesn't when only 45% of the most advanced order is built.
- **Cost:** the whole build, including 3,228 LLM calls, cost **$0.96**. One full run (14 actors × 4 rounds) costs about $0.015.
- **Next:**
  - calibrate actors on historical reactions in `events_log.csv` (did local makers really raise prices after the tariff? They did: +1.5% and +2%);
  - learn lever effect sizes from the pipeline data;
  - add Slack;
  - run more seeds.

## 9. Repo, how to run, team

```bash
pip install -r requirements.txt
python -m counterplay.demo        # (= make demo) offline, on cached results, ~10 s: tests, compare, pre-read, replay
python -m pytest -q               # 20 tests: economics + planted findings
make simulate                     # re-run the Monte Carlo (cached calls are free; needs OPENROUTER_API_KEY otherwise)
make agent                        # the Maritime agent locally on $PORT
make replay                       # live-style replay for the demo
```

- Repo: *(link)*
- Team: *(names, backgrounds)*
