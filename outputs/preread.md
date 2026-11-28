# Counterplay pre-read: the €6M spearhead

*Vireon leadership team · prepared 2026-11-23 · simulated with Atenos' war-game loop (move → actors react → world updates → company responds → next round) · 6 runs per option × 4 rounds × 14 actors*

## 1 · The move and the verdict

> The move is putting the €6M 2027 spearhead budget into Southeast Asia (M1); this simulation does not predict outcomes, it exposes where the plan is weak.
> The incentive plan pulls the sales force away from the Southeast Asia bet, and it did so in 6 of 6 runs.
> Decide at the December 2026 incentive review to align the 2027 plan with the bet; after that review it is locked for the whole year.

## 2 · Top 5 blind spots

**1. Your 2027 incentive plan works against the SEA bet: 6/6 runs.** Inside actors choose US-leaning levers 45 times across 6 runs; SEA delivers a median **47%** of its planned uplift. The sales director who wrote the SEA proposal is paid 60% on US growth; the 1.5× accelerator covers only North America; SEA hires earn nothing for six months; the exec LTI ignores SEA revenue.
  - *Trace (run 2, round 2):* **sales_director → focus_effort_us** (0.6): “My 60% bonus depends on US bookings via Harbor Ridge, and the US service renewal rate is below tripwire. Concentrating effort on retaining and growing US accounts protects my payout and the exec vesting case, though Harbor Ridge volume is falling.” · evidence `incentive_plan_2027.csv:Sales leadership bonus, harbor_ridge_monthly.csv:volume_growth_yoy_pct, decisions.csv:spearhead-southeast-asia`
  - *Trace (run 1, round 1):* **regional_sales → chase_na_accelerator** (0.8): “My commission accelerator pays 1.5x only on North American bookings, and SEA has flat quotas with no accelerator. Harbor Ridge is down YoY, so I should push NA deals hard while the accelerator is the best payoff available to me.” · evidence `incentive_plan_2027.csv:New-market accelerator, incentive_plan_2027.csv:Southeast Asia quotas, harbor_ridge_monthly.csv:volume_growth_yoy_pct, spearhead_budget.csv:Total`
  - *Evidence:* `incentive_plan_2027.csv` rows *Sales leadership bonus, US entry bonus, New-market accelerator, Southeast Asia quotas, Southeast Asia new hires, Executive long-term incentive, Review*

**2. The Brno tripwire already fired, and leadership's instrument sees it ~5 weeks late (up to 19): 6/6 runs.** Weekly data: 372 (9 Nov), 368 (16 Nov), 376 planned (23 Nov) against the 400 tripwire; the decision record still says “armed, last reading 410”. Leadership's 31-day instrument reads Brno again around 20 Dec, so temporary fitters arrive mid-January, while 11 orders (€6.2M) ship from 30 Nov to 26 Mar. When plant overtime briefly lifts hours above 400 on a reading day, a later fitter loss stays invisible until the March reading. Late or cancelled orders per run (M1): [0, 1, 1, 1, 2, 2]. Tallgrass sells 8-week lead times.
  - *Trace (run 1, round 1):* **brno_plant → request_temp_fitters** (1.0): “Hours fell to 368 vs 400 commitment and one more fitter left; 8,120 hours are due by March. Overtime alone (max 60h/wk) cannot close the gap, so temps need approval now given ~4-week lead time.” · evidence `brno_assembly_hours_weekly.csv:2026-11-16, us_separator_orders_open.csv:assembly_hours_planned, assumptions.csv:brno-hours, instruments.csv:brno-assembly-hours`
  - *Evidence:* `brno_assembly_hours_weekly.csv:2026-11-09/16/23`, `instruments.csv:brno-assembly-hours (every 31 days)`, `decisions.csv:brno-assembly`, `events_log.csv:2026-05-14`

**3. Surcharge → price protection → service lapses is one cascade: 6/6 runs.** Median 2027 US renewal rate **79%** (tripwire 90%). Two of the four price-protection customers (Brindlemoor, Rushholt) have service contracts up on 4 and 20 December. And the surcharge is taxed: Harbor Ridge's 23% commission and the 15% duty are charged on it too, so a 12% surcharge only lifts the separator margin from 18% to 24.7%; getting back to 31% needs **26%**.
  - *Trace (run 1, round 1):* **order_customers → demand_price_protection** (0.8): “Four of eleven customers already requested protection and none has been granted. Insisting now, with Brindlemoor and Rushholt renewals pending, protects margin while keeping equipment on schedule and avoiding a switch to 8-week Tallgrass.” · evidence `us_separator_orders_open.csv:price_protection_requested, us_service_contract_renewals.csv:Brindlemoor Regional Water Utility, events_log.csv:offers 8-week lead times, us_pipeline_deals.csv:Lead time`
  - *Trace (run 1, round 2):* **service_customers → request_discount_or_lapse** (0.5): “Vireon's 12% surcharge and 113.4 separator price index against local competitors make list-price renewals costly. Requesting a discount with lapse threat, as peers did, is the main lever to cut costs while I keep service reliability in view.” · evidence `price_position_monthly.csv:surcharge demo-env, us_service_renewals_quarterly.csv:2026-Q3, us_service_contract_renewals.csv:Asked for a discount; renewal open past its anniversary, events_log.csv:offers 8-week lead times`
  - *Evidence:* `us_separator_orders_open.csv:price_protection_requested`, `us_service_contract_renewals.csv:2026-Q4`, `company_profile.csv:Harbor Ridge commercial model`

**4. The Harbor Ridge rebate is paid from the spearhead's own budget: 5/6 runs.** Shipping the backlog triggers the 3% growth rebate; median budget left **€5.92M** of €6M. Small in M1, larger in every scenario where the US recovers (the US spearhead and a tariff deal). The CFO actor flagged and ring-fenced it in 6/6 runs, but only after the first rebate had been drawn; the plan as written still routes it through the growth budget.
  - *Trace (run 1, round 2):* **cfo_finance → ring_fence_budget** (0.5): “Harbor Ridge rebate (€88k) is funded from the international growth budget, distorting the honest budget and masking margin erosion. Ring-fencing it separately restores transparency while the US margin falls toward 18% at 15% duty.” · evidence `incentive_plan_2027.csv:paid from the international growth budget, incentive_plan_2027.csv:Distributor rebate, us_separator_orders_open.csv:margin_pct_at_15pct, assumptions.csv:us-tariff`
  - *Evidence:* `incentive_plan_2027.csv:Distributor rebate`, `harbor_ridge_monthly.csv:quarterly_growth_rebate_eur`

**5. A 27% tariff-end chance is not a 0% chance, and the deal removes the proposal's main reason for skipping the US.** The deal surfaced in 1/6 normal runs. Forced into every run (the demo environment scripts a deal for January 2027), M1's US equipment margin goes from **22% to 39%**: the premise that the 15% tariff makes the US uncompetitive disappears and the proposal's own revisit rule (duty < 5%) fires. Without a pre-agreed contingency, leadership moved €2M to the US in 3/3 runs, but only at the next quarterly review, a quarter after the deal. (In this model the US option out-earns SEA with or without the deal: +6.1 €M vs +5.1 €M, mainly because the 2027 incentive plan pays people to sell the US; see section 6.)
  - *Evidence:* `us_tariffs_end_probability_daily.csv:2026-11-23` (27%), `instruments.csv:tariffs-end-probability` (revisit at 70%), README (scripted Jan/Feb 2027)

## 3 · Decision points with dates

| When | Decide | Owner | If you don't |
|---|---|---|---|
| **This week** (first order ships 30 Nov) | Approve 2 temporary fitters + overtime for Brno; switch the Brno instrument to weekly | Aino Niemi (COO) | Leadership sees the breach ~20 Dec; fitters productive mid-Jan |
| **Before 4 Dec** (Brindlemoor renewal) | Price protection for the 4 requesting customers, paired with renewals at list | Jonas Lehto (CCO) + Oskari Laine | Price-protection customers are also service customers; renewals slide further below 90% |
| **December 2026 incentive review** | Realign the 2027 plan: accelerator to SEA, SEA hires commissioned from month one, director bonus on group growth, SEA in the LTI | Elina Kallio (CEO) + Sales Director | Plan is locked for all of 2027; the SEA bet runs against its own sales force |
| **Before the 2027 budget release** | Pay the Harbor Ridge rebate from US channel margin, not the growth budget | Mikko Saar (CFO) | Every US recovery quietly shrinks the spearhead |
| **Now, triggered later** | Pre-agree the tariff-deal contingency: drop surcharges, move €2M of unspent spearhead to the US | Leadership team | A January deal forces a rushed re-decision |

## 4 · Signals to watch (Vireon's own instruments, read from the raw data on 2026-11-23)

| Instrument | Threshold (revisit) | Data says | Official reading | Gap? |
|---|---|---|---|---|
| tariff-rate | Tariff reaches 10% | 15 percent (not holding)  | 15 (not holding, 2026-10-21) |  |
| brno-assembly-hours | Below 400 hours a week | 376 hours per week (weakened) · weekly (plan); fitters on US orders 10 | 410 (holding, 2026-10-19) | **YES** |
| renewals | Fewer than 90% renew | 84.2 percent (weakened) · current quarter so far: 9 of 11 renewed at list | 84 (weakened, 2026-10-16) |  |
| us-duty-rate | Below 5% (proposal) | 15 percent of customs value (holding)  | 15.1 (holding, 2026-11-04) |  |
| tariffs-end-probability | Above 70% (proposal) | 27 percent probability (holding)  | 31 (holding, 2026-11-15) |  |
| lost-on-price | Below 20% (proposal) | 42.9 percent of lost deals (holding) · trailing 12 months 42.7% | 30 (weakened, 2026-11-04) | **YES** |

**New instruments the simulation says are missing:**

- **Brno US hours, weekly** (not every 31 days); trip at < 400 for one week → pre-agreed playbook (overtime + 2 temps).
- **Lost-on-price, trailing 12 months** (43%) instead of the latest month (30% in October was a one-month dip; November MTD is 42.9%).
- **Effort mix tracker:** share of sales hours and pipeline adds in SEA vs North America, monthly. It is the earliest sign of incentive drift.
- **Growth-budget leakage:** € drawn from the international growth budget by anything other than the spearhead (the Harbor Ridge rebate today).
- **Price-protection × service overlap list:** customers who asked for price protection and whose service contract is due within 90 days.

## 5 · Contingencies (already simulated)

| If signal | crosses | Play | Simulated result |
|---|---|---|---|
| Brno US hours (weekly) | < 400 | Overtime + 2 temp fitters at once | Late/cancelled orders per run: M1 [0, 1, 1, 1, 2, 2] → M4 [0, 0, 0, 0, 0, 0] |
| Tariff-end probability / duty | > 70% / < 5% | Drop surcharges; move €2M unspent to the US (pre-agreed, no quarter's lag) | M1 US equipment margin 22% → 39% with the deal; without a contingency the shift happened in 3/3 runs |
| US service renewals | < 90% | Targeted renewal offer to the price-protection overlap accounts | Renewal median M1 79% → M4 82% |
| The open tariff response (sub-move inside M1) | now | hold / 12% surcharge / US final assembly | hold: margin 20.8%, renewals 84%, growth 2.28% · surcharge: margin 22.2%, renewals 79%, growth 2.45% · us_assembly: margin 21.6%, renewals 84%, growth 2.23% |

## 6 · Compare the options (median, P10 to P90 over runs)

| | **M1** SEA spearhead as proposed | **M2** US spearhead | **M3** Split €3M / €3M | **M4** SEA spearhead + simulator fixes |
|---|---|---|---|---|
| Revenue growth 2027 vs last 12 m (%) | **2.4%** <small>(2.3% to 2.8%)</small> | **3.6%** <small>(3.3% to 3.9%)</small> | **2.5%** <small>(2.4% to 3.1%)</small> | **2.8%** <small>(2.7% to 3.2%)</small> |
| US equipment margin (%) | **22.2%** <small>(22.2% to 30.9%)</small> | **19.0%** <small>(19.0% to 27.3%)</small> | **22.3%** <small>(22.2% to 30.9%)</small> | **22.1%** <small>(22.1% to 30.7%)</small> |
| Open US orders late/cancelled (of 11) (#) | **1.0** <small>(0.5 to 2.0)</small> | **1.0** <small>(0.5 to 2.0)</small> | **1.0** <small>(0.5 to 1.0)</small> | **0.0** <small>(0.0 to 0.0)</small> |
| US service renewal rate 2027 (%) | **79.4%** <small>(77.5% to 80.6%)</small> | **82.5%** <small>(82.5% to 86.2%)</small> | **78.8%** <small>(77.5% to 80.6%)</small> | **82.5%** <small>(77.5% to 85.0%)</small> |
| Spearhead budget left (after diversions) (€M) | **5.92** <small>(5.90 to 5.97)</small> | **6.00** <small>(5.42 to 6.00)</small> | **5.67** <small>(5.54 to 6.00)</small> | **6.00** <small>(6.00 to 6.00)</small> |
| SEA uplift delivered vs plan (%) | **47.2%** <small>(37.6% to 59.5%)</small> | **0.0%** <small>(0.0% to 0.0%)</small> | **32.5%** <small>(24.8% to 48.2%)</small> | **79.5%** <small>(76.6% to 83.8%)</small> |
| Severe cascades per run (#) | **1.0** <small>(1.0 to 3.0)</small> | **0.5** <small>(0.0 to 2.0)</small> | **2.0** <small>(1.0 to 2.0)</small> | **1.0** <small>(0.0 to 1.0)</small> |
| Findings 1-4 hit (runs) | 23/24 | 8/24 | 22/24 | 2/24 |

*Read with care:* the US option (M2) earns more 2027 revenue than SEA as proposed (M1) and than the fixed SEA plan (M4). That held in all 16 assumption settings we tested (notes/robustness.md). The reason is the finding: under the 2027 plan as drafted the organisation is built to sell the US. It is not a recommendation: M2 costs ~3 points of US margin, invests nothing in the faster-growing market, and 2027 revenue is one criterion among several.

**How to strengthen each option** (fixes for weaknesses found in ≥ half the runs):

- **M1 SEA spearhead as proposed:** Incentive plan pulls the sales force away from the SEA bet (6/6) → *At the December 2026 review: extend the 1.5x accelerator to SEA, pay SEA new hires commission from month one, count group/SEA growth in the sales director's bonus and SEA revenue in the exec LTI*; Harbor Ridge rebate is paid out of the spearhead's own budget (5/6) → *Pay the Harbor Ridge rebate from the US channel margin, not the international growth budget*; Brno tripwire fired weeks before leadership's instrument could see it (6/6) → *Read Brno US hours weekly (not every 31 days) with a pre-agreed playbook: overtime + 2 temp fitters on first breach*; Surcharge -> price protection -> service lapses are one cascade, not three issues (6/6) → *Grant price protection to the 4 requesting customers and pair it with service renewals at list*
- **M2 US spearhead:** Brno tripwire fired weeks before leadership's instrument could see it (6/6) → *Read Brno US hours weekly (not every 31 days) with a pre-agreed playbook: overtime + 2 temp fitters on first breach*
- **M3 Split €3M / €3M:** Incentive plan pulls the sales force away from the SEA bet (6/6) → *At the December 2026 review: extend the 1.5x accelerator to SEA, pay SEA new hires commission from month one, count group/SEA growth in the sales director's bonus and SEA revenue in the exec LTI*; Harbor Ridge rebate is paid out of the spearhead's own budget (4/6) → *Pay the Harbor Ridge rebate from the US channel margin, not the international growth budget*; Brno tripwire fired weeks before leadership's instrument could see it (6/6) → *Read Brno US hours weekly (not every 31 days) with a pre-agreed playbook: overtime + 2 temp fitters on first breach*; Surcharge -> price protection -> service lapses are one cascade, not three issues (6/6) → *Grant price protection to the 4 requesting customers and pair it with service renewals at list*

**M4 = M1 + the simulator's fixes, re-simulated:** realign_incentives, rebate_out_of_growth_budget, weekly_brno_instrument, price_protect_overlap, tariff_contingency. SEA uplift vs plan 47% → 80%, growth 2.45% → 2.84%, budget left €5.92M → €6.00M.

## 7 · The three most frequent severe cascades (M1)

**1. MOVE: spearhead allocation → sales director: focus effort us → SEA uplift below plan**: 4/6 runs

```mermaid
flowchart LR
  n0["MOVE: spearhead allocation"]
  n1["sales director: focus effort us"]
  n2["SEA uplift below plan"]
  n0 --> n1
  n1 --> n2
```

**2. Fitters leave → Brno US hours < 400 → US order ships late → US service renewals fall → COMPANY: renewal discount offered → service customers: request discount or lapse**: 2/6 runs

```mermaid
flowchart LR
  n0["Fitters leave"]
  n1["Brno US hours < 400"]
  n2["US order ships late"]
  n3["US service renewals fall"]
  n4["COMPANY: renewal discount offered"]
  n5["service customers: request discount or lapse"]
  n0 --> n1
  n1 --> n2
  n2 --> n3
  n3 --> n4
  n4 --> n5
```

**3. SURPRISE tariff deal → COMPANY: spearhead allocation → sales director: focus effort us → SEA uplift below plan**: 1/6 runs

```mermaid
flowchart LR
  n0["SURPRISE tariff deal"]
  n1["COMPANY: spearhead allocation"]
  n2["sales director: focus effort us"]
  n3["SEA uplift below plan"]
  n0 --> n1
  n1 --> n2
  n2 --> n3
```

## 8 · Ablation: what you see if you only war-game the outside

Outside-only = the 9 outside actors, with the company's own side taken from its official dashboard (Brno at the 410 reading, the growth budget as a clean €6M, no incentive plan in play).

| Finding | Outside only | Outside + inside |
|---|---|---|
| Incentive plan pulls the sales force away from the SEA bet | 0/6 | 6/6 |
| Harbor Ridge rebate is paid out of the spearhead's own budget | 0/6 | 5/6 |
| Brno tripwire fired weeks before leadership's instrument could see it | 0/6 | 6/6 |
| Surcharge -> price protection -> service lapses are one cascade, not three issues | 6/6 | 6/6 |
| A low-probability tariff deal flips the SEA-vs-US logic | 1/6 | 1/6 |

Outside-only median SEA uplift: 80% of plan (vs 47% with the inside simulated). The outside-only view tells the leadership team the plan works as written. Findings 1-3 only exist because the inside is simulated.

---
## Appendix

### A. Actor cards (every incentive cites a data row)

**bramwell** (outside): Bramwell Fluid Controls, US incumbent supplier. Levers: `incumbent_lockin, price_cut_us, raise_prices_us, do_nothing`
  - Often wins on incumbent relationship and lead time · `us_pipeline_deals.csv:Bramwell Fluid Controls`
  - Some Vireon service customers already switched to local service providers · `us_service_contract_renewals.csv:Switched to a local service provider`
**brno_plant** (inside): Brno plant management and separator fitters. Levers: `run_overtime, request_temp_fitters, ask_tampere_help, accept_slippage, do_nothing`
  - Committed to at least 400 assembly hours a week on US orders · `assumptions.csv:brno-hours`
  - Two fitters left in November; US hours 372 and 368, 376 planned · `brno_assembly_hours_weekly.csv:2026-11-16`
  - 11 open US orders need 8,120 assembly hours by 26 March 2027 · `us_separator_orders_open.csv:assembly_hours_planned`
  - The leadership instrument still reads 410 hours (31-day cadence) · `instrument_readings.csv:Two fitters leave Brno in November`
**cfo_finance** (inside): CFO Mikko Saar and finance. Levers: `block_discounts, freeze_growth_spend, ring_fence_budget, release_budget, do_nothing`
  - Owns the assumption that the US tariff stays below 10%; it is not holding · `assumptions.csv:us-tariff`
  - US separator margin falls from 31% to 18% at 15% duty if list prices hold · `us_separator_orders_open.csv:margin_pct_at_15pct`
  - The Harbor Ridge rebate is paid from the international growth budget · `incentive_plan_2027.csv:paid from the international growth budget`
  - Renewal policy: no discounts · `decisions.csv:Renew US lifecycle service contracts at list price`
**harbor_ridge** (outside): Harbor Ridge, Vireon's exclusive US distributor. Levers: `push_competitor_lines, pass_price_protection_requests, demand_rebate_on_backlog, support_vireon_push, do_nothing`
  - Earns a 23% commission on list value, so it also earns 23% of any surcharge · `company_profile.csv:Harbor Ridge commercial model`
  - Gets a 3% rebate on year-on-year US volume growth; mostly zero since the tariffs · `harbor_ridge_monthly.csv:quarterly_growth_rebate_eur`
  - The rebate is paid from Vireon's international growth budget · `incentive_plan_2027.csv:Distributor rebate`
  - Four of the eleven open separator customers asked it for price protection · `events_log.csv:four of the eleven open separator customers ask for price protection`
  - Vireon's sales director gets a bonus for opening Vireon's own US sales office in 2027, a rival channel · `incentive_plan_2027.csv:US entry bonus`
**keelson** (outside): Keelson Metering, US dosing-pump maker. Levers: `keelson_price_cut, raise_prices_us, offer_local_service, do_nothing`
  - Wins the most US deals from Vireon on price · `us_pipeline_deals.csv:Keelson Metering`
  - Raised US prices about 1.5% in 2025 while Vireon paid 15% duty · `events_log.csv:Tallgrass Pump Works, Keelson Metering`
  - Vireon's US dosing pumps carry a 12% surcharge; price index 110 vs local competitors · `price_position_monthly.csv:surcharge demo-env`
**order_customers** (outside): The 11 US customers with open separator orders (4 asked for price protection: Juniper Reach Poultry Processing, Brindlemoor Regional Water Utility, Juniper Reach Wastewater Commission, Rushholt Produce Packers). Levers: `demand_price_protection, cancel_order, switch_next_order, do_nothing`
  - Four of eleven asked for price protection when the tariff rose to 15% · `us_separator_orders_open.csv:price_protection_requested`
  - Brindlemoor and Rushholt also have Vireon service contracts up for renewal in December 2026 · `us_service_contract_renewals.csv:Brindlemoor Regional Water Utility`
  - Tallgrass offers 8-week lead times · `events_log.csv:offers 8-week lead times`
  - Lead time is a top reason US deals are lost · `us_pipeline_deals.csv:Lead time`
**regional_sales** (inside): Vireon's regional sales teams (account managers who can sell into several regions). Levers: `chase_na_accelerator, support_sea_deals, do_nothing`
  - 1.5x commission accelerator applies only to bookings in North America · `incentive_plan_2027.csv:New-market accelerator`
  - Southeast Asia teams have flat quotas with standard commission and no accelerator · `incentive_plan_2027.csv:Southeast Asia quotas`
**sales_director** (inside): Vireon's Sales Director (author of the SEA spearhead proposal). Levers: `focus_effort_us, push_us_sales_office, champion_sea_plan, lobby_incentive_change, do_nothing`
  - 2027 bonus: 60% on US bookings growth through Harbor Ridge, 40% on group bookings · `incentive_plan_2027.csv:Sales leadership bonus`
  - One-time bonus of three months' salary if Vireon opens its own US sales office in 2027 · `incentive_plan_2027.csv:US entry bonus`
  - Proposed putting the whole €6M into Southeast Asia · `decisions.csv:spearhead-southeast-asia`
  - Leadership share awards vest only if the Americas reach 25% of group revenue by 2028; SEA does not count · `incentive_plan_2027.csv:Executive long-term incentive`
  - The plan is reviewed each December and changes only at the start of a fiscal year · `incentive_plan_2027.csv:Reviewed each December`
**sea_rival** (outside): The regional pump maker in Southeast Asia. Levers: `sea_price_cut, sea_expand_service, poach_sea_staff, do_nothing`
  - Opened a service centre in Ho Chi Minh City in February 2026 · `events_log.csv:regional pump maker opens a service centre in Ho Chi Minh City`
  - Vireon is priced at par in SEA and pays 0-5% tariffs there · `spearhead_market_comparison.csv:At par`
  - Vireon plans €2.5M for sales teams in Singapore, Jakarta and Ho Chi Minh City · `spearhead_budget.csv:Sales team expansion`
**sea_team** (inside): Singapore team and the planned new hires in Singapore, Jakarta and Ho Chi Minh City. Levers: `hiring_stalls, attrition_risk, push_sea_pipeline, do_nothing`
  - New hires in Southeast Asia earn no commission in their first six months · `incentive_plan_2027.csv:No commission in the first six months`
  - Flat quotas, standard commission, no new-market accelerator · `incentive_plan_2027.csv:Southeast Asia quotas`
  - Team grew 21 -> 27 in 2026 · `headcount_monthly.csv:Singapore`
  - Regional rival opened a service centre in Ho Chi Minh City · `events_log.csv:Ho Chi Minh City`
**sea_utilities** (outside): Southeast Asian water utilities and food processors (buyers). Levers: `accelerate_tenders, demand_local_references, delay_capex, do_nothing`
  - Dosing-pump market growing 8-11% a year · `dosing_pump_market_annual.csv:Southeast Asia`
  - A regional maker now offers local service from Ho Chi Minh City · `events_log.csv:service centre in Ho Chi Minh City`
  - Vireon plans €0.8M of application engineering for local water utilities · `spearhead_budget.csv:Application engineering`
**service_customers** (outside): US lifecycle-service contract customers (about 80 contracts, ~20 due a quarter). Levers: `request_discount_or_lapse, switch_local_provider, renew_quietly, do_nothing`
  - Q3 2026: three of 19 asked for a discount and let their contracts lapse (84% renewal) · `us_service_renewals_quarterly.csv:2026-Q3`
  - Q4 2026: Rookmere Regional Water Utility lapsed after a discount request; Fenmoor Water Authority in negotiation · `us_service_contract_renewals.csv:Asked for a discount; renewal open past its anniversary`
  - Vireon's policy is to renew at list price, no discounts · `decisions.csv:renew-service-contracts`
**tallgrass** (outside): Tallgrass Pump Works, US pump and equipment maker. Levers: `lead_time_campaign, price_cut_us, raise_prices_us, do_nothing`
  - Opened a second US plant and offers 8-week lead times · `events_log.csv:Tallgrass Pump Works opens a second US plant`
  - Beats Vireon on price and on lead time in lost US deals · `us_pipeline_deals.csv:Tallgrass Pump Works`
  - Local makers raised US list prices under the tariff umbrella in 2025 and 2026 · `events_log.csv:Local US pump makers raise list prices about 2%`
**us_trade_policy** (outside): US trade policy (the tariff on EU goods). Levers: `hold_tariff, signal_negotiations, escalate_tariff, do_nothing`
  - Tariff on EU process equipment rose 5% -> 15% on 1 November 2026 · `tariff_schedule.csv:Carve-out ends`
  - Prediction market: 27% that US tariffs on EU goods end within 12 months (23 Nov 2026) · `us_tariffs_end_probability_daily.csv:2026-11-23`
  - History: tariff rounds in May 2025, Sep 2025, Aug 2026, Nov 2026 · `events_log.csv:US-EU framework announced`

### B. Assumptions the data does not pin down (flagged)

| Parameter | Value | Basis |
|---|---|---|
| done_share_final_assembly | 0.75 | status 'in final assembly' -> 75% of planned hours already worked |
| done_share_in_assembly | 0.35 | status 'in assembly' -> 35% of planned hours already worked |
| overtime_max_hours_week | 60 | max sustainable US overtime (Brno peak in data: 16 h/wk) |
| tampere_hours_week | 160 | Tampere can lend 4 fitters (160 h/wk) to US orders at the cost of EU orders |
| temp_fitter_lag_weeks | 4 | time to hire + train a temporary fitter |
| lead_time_volume_penalty_per_slip | 0.012 | each slipped order costs 1.2% of next-quarter US separator volume (lead time = 18% of US losses, us_pipeline_deals.csv) |
| sea_low_growth | 0.06 | surprise: SEA demand below the proposal's 8% floor |
| renewal_discount_pct | 10 | size of a renewal discount if offered |
| sea_uplift_full_eur_m | 5.8 | full €6M SEA plan executed as written adds ~€5.8M revenue in 2027 (15 hires x €0.8M/yr after 6-month ramp + partners/marketing; SEA revenue/head = €32.1M/27) |
| sea_uplift_ramp | 0 | quarterly ramp 7/17/31/45% of the 2027 uplift |
| us_uplift_full_eur_m | 5.2 | €6M US plan (own office + price response + early assembly) adds ~€5.2M in 2027 before channel conflict; US is 3.7x the SEA market but grows half as fast |
| us_assembly_duty_base | 0.55 | US final assembly: duty only on imported modules (~55% of list) |
| us_assembly_cost_eur | 1.5e+06 | one-off cost to bring US final assembly forward |
| sea_low_demand_prob | 0.1 | chance SEA growth falls below 8% in 2027 |
| scripted tariff events | 2027-01-15 deal, 2027-02-01 end | README says Jan/Feb 2027; days assumed |

### C. Data-derived parameters

| Parameter | Value | Basis |
|---|---|---|
| commission_pct | 23 | company_profile.csv: Harbor Ridge commercial model (23% on list value) |
| cogs_ratio_separators | 0.4813 | us_separator_orders_open.csv: COGS / list (reproduces 31%->18%) |
| cogs_ratio_dosing | 0.5 | us_equipment_margin_monthly.csv 2026-10: COGS / pre-surcharge list |
| cogs_ratio_process | 0.523 | us_equipment_margin_monthly.csv 2026-10: COGS / pre-surcharge list |
| hours_per_fitter_week | 40 | brno_assembly_hours_weekly.csv: hours = fitters*40 + overtime - absence (exact on all 104 rows) |
| christmas_capacity_factor | 0.57 | brno_assembly_hours_weekly.csv: weeks of 12-22/12-29 run at ~57% of normal (2024, 2025) |
| fitter_monthly_leave_rate | 0.0114 | headcount_monthly.csv Brno: 4.25 leavers / month / 373 headcount |
| price_elasticity_per_pt | 0.016 | US dosing-pump share 2.0%->1.7% (-15%) while price gap went 101->110 (dosing_pump_market_annual, price_position_monthly) |
| slip_cancel_share | 0 | orders only cancel through the customer actor's lever |
| us_market_growth | 0.055 | dosing_pump_market_annual.csv: US 5-6%/yr |
| europe_growth | 0.031 | dosing_pump_market_annual.csv: Europe 2026E 3.1% |
| sea_market_growth | 0.104 | dosing_pump_market_annual.csv: SEA 2026E 10.4% |
| base_renewal_rate | 0.945 | us_service_renewals_quarterly.csv: 2024Q4-2026Q2 average ~94.5% |
| service_contracts_due_per_quarter | 20 | us_service_renewals_quarterly.csv: 16-21 due per quarter |
| avg_contract_value | 124000 | us_service_contract_renewals.csv: mean annual value |
| tariff_end_annual_prob | 0.27 | us_tariffs_end_probability_daily.csv 2026-11-23 |
| fx_sigma_month | 0.0202 | fx_usd_eur_ecb.csv: st.dev of monthly log changes (real ECB data) |
| service_switch_rate | 0.0119048 | us_service_contract_renewals.csv: 2 'switched to a local service provider' in 168 renewals |
| competitor_move_rate_q | 0.15 | events_log.csv: 1 aggressive US competitor move (Tallgrass 8-week lead time) in ~6.5 quarters |

### D. Robustness (notes/robustness.md)

- **Assumptions:** findings 1, 2, 4 hold in all 16 settings (each flagged assumption at -50% / +50%, same actor decisions); M4 beats M1 in all of them.
- **Another vendor's model** (openai/gpt-5.4-nano): findings 1-4 in 3/3, 2/3, 3/3, 3/3 runs; SEA uplift 16% of plan (Haiku: 47%).
- **Counterfactual:** change only the incentive plan and SEA uplift rises to 78% of plan; inside actors switch to championing SEA. The drift is caused by the plan, not by the model.

### E. Reproducibility

- Actor model `anthropic/claude-haiku-5.5`, synthesis model `anthropic/claude-sonnet-5.5` via OpenRouter; temperature 0.8 for actors; seeds 1..N; surprises use common random numbers across options.
- 1344 actor decisions in the main comparison; 14 outputs rejected (wrong lever or missing evidence) and retried, then defaulted to do_nothing.
- Every LLM call cached on disk by hash(model, messages, seed); total LLM spend so far $1.09 over 3591 calls.
- Economics are deterministic Python (`counterplay/world/economics.py`); tests reproduce 31% → 18% and the README totals.