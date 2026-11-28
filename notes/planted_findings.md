# Planted findings: verified from the data (Checkpoint 2)

All asserted in [tests/test_planted_findings.py](../tests/test_planted_findings.py) (11 tests, passing).
These are the **acceptance test** for the simulator: actors grounded in these rows should rediscover them without being told.

---

## 1. The 2027 incentive plan works against the Southeast Asia proposal  ★ headline

| Evidence row (`incentive_plan_2027.csv`, by `component`) | Terms |
|---|---|
| Sales leadership bonus | Sales director: **60% on US bookings growth through Harbor Ridge**, 40% group |
| US entry bonus | Sales director: one-time 3 months' salary **when Vireon opens its own US sales office in 2027** |
| New-market accelerator | Regional sales teams: **1.5× commission only on North America** |
| Southeast Asia quotas | SG/Jakarta/HCMC: **flat quotas, standard commission, no accelerator** |
| Southeast Asia new hires | **No commission in the first six months** |
| Executive long-term incentive | Vests only if **Americas reach 25% of group revenue by end 2028; SEA revenue does not count** |
| Review | **Reviewed each December; changed only at the start of a fiscal year** |

Supporting: `spearhead_budget.csv` puts €2.5M of the €6M into new SEA sales hires, who earn nothing for 6 months. US share of group revenue (last 12 months, `revenue_margin_monthly.csv`) is **~14.4%**, far from the 25% LTI target. Every leader's equity pulls toward the US, and the SEA bet can never move it.

Notably, the **sales director who wrote the SEA proposal is paid 60% on US growth**. Their own bonus works against their own recommendation.

**Decision point:** the December 2026 incentive review. Miss it and the plan is locked for all of 2027.

## 2. Harbor Ridge's 3% rebate is paid from the same pot as the spearhead

- `incentive_plan_2027.csv`, *Distributor rebate*: "3% rebate on US volume growth, **paid from the international growth budget**".
- `harbor_ridge_monthly.csv`, `quarterly_growth_rebate_eur`: mostly 0 since the tariffs. But any US recovery (tariff deal, US spearhead, price response) triggers rebate payments out of the budget meant for the spearhead. The €6M isn't really €6M.

## 3. A tripwire already fired, and nobody saw it

| Source | Value |
|---|---|
| `decisions.csv` brno-assembly, `tripwire_status_2026_11_23` | "Armed: last instrument reading 410 on 2026-10-19" |
| `instruments.csv` brno-assembly-hours, `cadence` | **every 31 days** (threshold: below 400) |
| `brno_assembly_hours_weekly.csv` 2026-11-09 | **372** (first fitter left 2026-11-06) |
| `brno_assembly_hours_weekly.csv` 2026-11-16 | **368** |
| `brno_assembly_hours_weekly.csv` 2026-11-23 (plan) | **376** (second fitter left 2026-11-20) |

The next 31-day reading is around 2026-11-19 at the earliest, and none is recorded. The breach has run for 2+ weeks.

**Stronger than the brief:** `us_separator_orders_open.csv` needs **8,120 planned assembly hours** by 2027-03-26 (17.6 weeks, including two Christmas weeks at ~57% capacity). At 376 h/week Brno supplies ~6,300 h. How much is already built is not in the data; with our flagged assumption (orders "in final assembly" 75% done, "in assembly" 35% done) ~6,700 h remain, so **the backlog is short at today's hours and only just fits at the 400-hour threshold**. One more fitter leaving (29% chance per quarter at Brno's leaver rate) makes orders late even at 400. The economics test `test_backlog_slips_at_376_but_not_on_the_dashboard` shows this.

Why it matters: lead time is a top US loss reason (≥20 lost deals in the last 12 months, `us_pipeline_deals.csv`). `events_log.csv` 2026-05-14 says **Tallgrass Pump Works opened a second US plant with 8-week lead times**.

## 4. The customer cascade has started

- `us_separator_orders_open.csv`, `price_protection_requested = yes`: Juniper Reach Poultry Processing, Brindlemoor Regional Water Utility, Juniper Reach Wastewater Commission, Rushholt Produce Packers (both segments: water utilities and food processors).
- `us_service_renewals_quarterly.csv`: 2026-Q2 **94.4%** → 2026-Q3 **84.2%** (threshold 90). 3 lapsed after a discount request: Kettlewick Wastewater Commission, Garnetholt Beverage Company, Fenmoor Municipal Water District (`us_service_contract_renewals.csv`).
- **Overlap (found by the test):** Brindlemoor and Rushholt, two of the four price-protection customers, have service contracts **due in 2026-Q4, not yet decided**. Q4 already has Rookmere Regional Water Utility lapsed after a discount ask and Fenmoor Water Authority in negotiation after one. Pricing (surcharge) and service-renewal policy are one decision, not two.

## 5. October's "lost on price = 30%" is a one-month dip

`us_lost_deals_price_share_monthly.csv`:

| month | monthly | trailing 12m |
|---|---|---|
| 2026-09 | 45.5% | 44.6% |
| **2026-10** | **30.0%** (the hand reading in `instrument_readings.csv`, 2026-11-04) | **43.0%** |
| 2026-11 MTD | 42.9% | 42.7% |

Recomputed from `us_pipeline_deals.csv` (Nov 2025–Oct 2026): **43%**. Reading only the latest month suggests US price pressure is easing. It isn't.

## 6. Tariff-end probability is low, but the scripted world has a deal

`us_tariffs_end_probability_daily.csv`: November 2026 ranges **27–32%** (the brief said 27–31; the peak is 32 on 2026-11-07), 27% on 2026-11-23. The revisit level is **70%** (`instruments.csv`). The README says the demo environment scripts **a tariff deal in Jan 2027 and tariffs ending in Feb 2027**, left out of the data. In the simulator this becomes a surprise card (≈30% over 12 months, so ~8% per quarter) and the replay demo's turning point.

---

## Correction to the brief
- Finding 6 range: **27–32%**, not 27–31%.
