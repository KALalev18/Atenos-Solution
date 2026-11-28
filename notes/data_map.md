# Vireon data map (Checkpoint 1)

Today in the case: **2026-11-23**. Monthly files run 2024-12 to 2026-11 (Nov 2026 = flash / month-to-date). All money EUR.
`source` column: `demo-env` = Atenos' scripted values (the story), `generated` = seeded mock data around them.

## How the files link

```
decisions.decision_id ──< assumptions.decision_id
assumptions.assumption_id ──< instruments.assumption_id
instruments.instrument_id ──< instrument_readings.instrument_id
instruments.data_file ──> the raw series that instrument *should* read (brno_assembly_hours_weekly, us_lost_deals_price_share_monthly, ...)

customers.customer_id ──< us_pipeline_deals.customer_id
                      ──< us_separator_orders_open.customer_id
                      ──< us_service_contract_renewals.customer_id

us_pipeline_deals ──(aggregates)──> us_lost_deals_price_share_monthly, deals_closed_monthly (US rows)
us_service_contract_renewals ──(aggregates)──> us_service_renewals_quarterly
us_equipment_margin_monthly ──(sums to)──> harbor_ridge_monthly; = US equipment rows of revenue_margin_monthly
tariff_schedule / us_duty_rate_eu_dosing_pumps_monthly ──> us_tariff on separators & pumps
```

Decision chain (4 decisions → 6 assumptions → 6 instruments):

| decision | assumption | instrument | cadence | status 2026-11-23 |
|---|---|---|---|---|
| hold-us-prices | us-tariff (<10%) | tariff-rate | every 31 days | **fired** (15% from 2026-11-01); response open |
| brno-assembly | brno-hours (≥400 h/wk) | brno-assembly-hours | every 31 days | "armed, last reading 410" (**weekly data: 372, 368, 376 plan**) |
| renew-service-contracts | renewal-rate (≥90%) | renewals | every 31 days | **fired** (84% Q3) |
| spearhead-southeast-asia | sea-demand, us-tariffs-stay-high, one-market-focus | us-duty-rate, tariffs-end-probability, lost-on-price | monthly / daily / monthly | proposed; armed |

## Files

**Decisions & tripwires**
- `decisions.csv` (4): the leadership decisions with rationale, alternative, tripwire and tripwire status on 2026-11-23. The SEA spearhead is the only one still `proposed`.
- `assumptions.csv` (6): the load-bearing assumption behind each decision, owner and latest status.
- `instruments.csv` (6): the indicator for each assumption, with holding/weakened/not-holding bands, cadence and the data file it should read.
- `instrument_readings.csv` (10): every reading actually taken (2026-07-06 → 2026-11-15). Last Brno reading = 410 on 2026-10-19.

**People & meetings**
- `people.csv` (6): CEO Elina Kallio, CFO Mikko Saar, CCO Jonas Lehto, COO Aino Niemi, EVP Services Oskari Laine, Sales Director (presenter, author of the SEA proposal).
- `meetings.csv` (3): October leadership meetings (weekly, tariff response, Brno capacity).
- `follow_ups.csv` (2): open actions: list tariff-exposed US orders; call the 3 lapsed service accounts.

**The move**
- `spearhead_budget.csv` (5): the €6.0M SEA plan: sales team 2.5, distributors/service 1.5, marketing 1.2, application engineering 0.8.
- `spearhead_market_comparison.csv` (5): the proposal's SEA vs US table (growth 8–11% vs 5–6%, tariff 0–5% vs 15%, price at par vs +12% surcharge).
- `dosing_pump_market_annual.csv` (9): market size/growth and Vireon share by region 2024–2026E. SEA market €458M growing ~10%; Vireon SEA dosing revenue only €13.4M (2.9% share). US €1.7B market, Vireon share falling 2.0 → 1.7%.

**US economics**
- `us_equipment_margin_monthly.csv` (72): US shipments per month × line: list value, surcharge, 23% commission, COGS, duty, margin.
- `harbor_ridge_monthly.csv` (24): Harbor Ridge channel units, commission, YoY volume growth at constant prices, quarterly 3% growth rebate (mostly 0).
- `us_separator_orders_open.csv` (11): the €6.2M open separator orders, all assembled in Brno, 8,120 assembly hours, ship 2026-11-30 → 2027-03-26, margin at 5% vs 15% duty, 4 ask for price protection.
- `price_position_monthly.csv` (192): Vireon price index vs local competitors by market × line; US surcharge.
- `tariff_schedule.csv` (12): US tariffs on pumps (1.7 → 11.7 → 15%) and separators (2 → 5 → 15% from 2026-11-01); SEA 0–5%.
- `us_duty_rate_eu_dosing_pumps_monthly.csv` (24): effective US duty on EU dosing pumps (15.0% since Sep 2025).
- `fx_usd_eur_ecb.csv` (25): **real** ECB USD/EUR month-end rates (only `TIME_PERIOD`, `OBS_VALUE` matter).
- `revenue_margin_monthly.csv` (384): group net revenue, cost of sales (incl. duty), gross margin by month × market × line. €513.8M in 2025, €526.7M Dec 25–Nov 26 (verified). Last 12 months: Nordics 173, Rest of Europe 245, US 76, **SEA 32**.

**Customers & competitors**
- `customers.csv` (180): fictional customers: market, US state, segment (water utility / food processor), channel, whether they hold a US service contract.
- `us_pipeline_deals.csv` (430): closed US deals with outcome, loss reason and competitor (Keelson Metering, Bramwell Fluid Controls, Tallgrass Pump Works, Cobalt Creek Process, Northgate Separation).
- `deals_closed_monthly.csv` (96): won/lost and loss reasons by month × market (US rows are sums of the pipeline).
- `us_lost_deals_price_share_monthly.csv` (24): monthly and trailing-12-month share of US losses on price.
- `us_service_contract_renewals.csv` (168): each US service contract renewal and its outcome / lapse reason.
- `us_service_renewals_quarterly.csv` (9): quarterly renewal rate (Q2 94%, Q3 84%, Q4 in progress: 9 renewed, 1 lapsed, 10 open).

**Inside the company**
- `incentive_plan_2027.csv` (8): sales/leadership incentives for 2027 (dated December 2026), including the Harbor Ridge rebate and the "reviewed each December" rule.
- `headcount_monthly.csv` (264): hires/leavers/headcount by month × site (Singapore team 21 → 27 in 2026).
- `brno_assembly_hours_weekly.csv` (104): weekly Brno fitters and hours on US vs other orders; US work started 2026-08-31.
- `sites.csv` (11): the 11 countries and what each site does.
- `company_profile.csv` (15): company facts incl. the **Harbor Ridge commercial model** (DDP, importer of record, 23% commission on list).

**Signals**
- `us_tariffs_end_probability_daily.csv` (572): prediction market, tariffs end within 12 months. 27% on 2026-11-23 (revisit at 70%).
- `events_log.csv` (36): dated timeline 2025-04-09 → 2026-11-20 (tariffs, competitor moves, decisions, readings, fitters leaving). Use as actor-calibration evidence.

**Docs**
- `data/docs/vireon-case-background.pdf`: 3 pages. Company, SEA proposal + "what would need to be true", US tariff brief, decision/signal table.

## Verified on load
- Open orders: €6,200,000 list; margin **31.0% at 5% duty → 18.0% at 15%** (net revenue after 23% commission, duty on list). ✅ README.
- Group revenue totals match README. ✅

## Early observations beyond the brief's six (to test in Phase 2)
1. **Brno can't build the backlog even at 400 h/week.** The open orders need 8,120 assembly hours (820 in final assembly, 2,270 in assembly, 5,030 scheduled). From 2026-11-23 to the last ship date (2027-03-26, 17.6 weeks), 376 h/week gives ~6,600 h, and the 400 h/week the assumption promises gives ~7,000 h. So the tripwire threshold itself may be set too low. To quantify: work already done on "in assembly" orders.
2. **Price protection meets service renewals.** Two of the four price-protection customers (Brindlemoor Regional Water Utility, Rushholt Produce Packers) have service contracts **due for renewal in 2026-Q4, not yet decided**. Sedgewick Reach Produce Packers (open order) already let its contract lapse in 2025-Q4. Q4 also has Rookmere Regional Water Utility lapsed after a discount request and Fenmoor Water Authority in negotiation after one. The cascade is live this quarter.
3. **Lead time costs as much as price for some rivals.** Over the last 12 months of US losses, Keelson Metering won 21 on price / 9 on lead time; Tallgrass 17 / 7; Bramwell 17 / 9. Slippage from Brno feeds straight into a known loss reason.
4. **Harbor Ridge's October +10.8% YoY is a pull-forward** (5 separators shipped before the tariff, none in November; Nov flash −27%). The Q4 growth rebate trigger is noisy.
