"""Step 4: the company responds.

Candidate responses come from a fixed menu, triggered only by what the
company can SEE through its instruments (31-day cadence unless the move adds
a weekly instrument). Each candidate is scored by a deterministic one-round
projection; the move's policy picks one; the alternatives are logged.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from counterplay.world import economics as E
from counterplay.world.params import v
from counterplay.world.state import WorldState


@dataclass
class Option:
    id: str
    issue: str
    desc: str
    apply: Callable[[WorldState], None]
    cost_eur: float = 0.0


def _set(s, var, val, why, parents=None, eur=0.0):
    return s.set(var, val, f"COMPANY: {why}", "company", actor="company", parents=parents or [], eur_impact=eur)


def _grant_pp(s: WorldState):
    for o in s.orders:
        if o.price_protection_requested and o.shipped_on is None and not o.cancelled:
            o.price_protected = True
    s.note("price_protection", "COMPANY: grants price protection to the 4 requesting customers", "company",
           actor="company", parents=[p for p in [s.last_delta("pp_pressure")] if p is not None])


def candidates(s: WorldState, policy: str, early: bool = False) -> list[Option]:
    opts: list[Option] = []
    sees_brno = s.inside_on and not early and not s.flags.get("brno_approved")
    brno_bad = s.inside_on and any(h < 400 for _, h in s.brno_weekly_log[-6:])
    open_orders = [o for o in s.orders if o.shipped_on is None and not o.cancelled]
    if sees_brno and brno_bad and open_orders:
        p = [s.last_delta("brno_breach")]
        opts += [
            Option("brno_overtime", "brno", "Fund overtime on US assembly (+40 h/wk)",
                   lambda s: _set(s, "overtime_h", min(v("overtime_max_hours_week"), s.overtime_h + 40), "overtime +40 h/wk on US orders", p), 30_000),
            Option("temp_fitters", "brno", "Hire 2 temporary fitters (productive in ~4 weeks)",
                   lambda s: (s.temp_fitters_pending.append((s.brno_weekly_log[-1][0], 2)),
                              s.note("temp_fitters", "COMPANY: 2 temporary fitters hired for Brno", "company", actor="company", parents=p)), 60_000),
            Option("tampere_help", "brno", "Move 160 h/wk of US assembly to Tampere (delays some EU orders)",
                   lambda s: _set(s, "extra_capacity_h", s.extra_capacity_h + v("tampere_hours_week"), "Tampere lends 160 h/wk to US orders", p), 250_000),
            Option("brno_hold", "brno", "Keep the Brno plan as is", lambda s: None, 0),
        ]
    pp_open = [o for o in open_orders if o.price_protection_requested and o.surcharge_pct > 0 and not o.price_protected]
    if pp_open and s.pp_pressure >= 0.2:
        opts += [
            Option("grant_pp", "price_protection", "Grant price protection to the 4 requesting customers", _grant_pp,
                   sum(o.list_eur * o.surcharge_pct / 100 * 0.77 for o in pp_open)),
            Option("refuse_pp", "price_protection", "Refuse price protection; keep the surcharge", lambda s: None, 0),
        ]
    if s.renewal_rate < 0.90 and not s.renewal_discount_offered:
        opts += [
            Option("renewal_discount", "renewals", "Offer a 10% renewal discount to at-risk service accounts",
                   lambda s: _set(s, "renewal_discount_offered", True, "offers 10% renewal discounts (tripwire fired)",
                                  [s.last_delta("renewal_rate")]), 0),
            Option("renewal_hold", "renewals", "Keep renewing at list price", lambda s: None, 0),
        ]
    if s.tariff_deal and s.round <= 3:
        if s.surcharge_sep_pct > 0 or s.surcharge_pump_pct > 0:
            opts += [
                Option("drop_surcharge", "tariff_deal", "Drop the US surcharges after the tariff deal",
                       lambda s: (_set(s, "surcharge_sep_pct", 0.0, "drops separator surcharge after tariff deal", [s.last_delta("duty_sep_pct")]),
                                  _set(s, "surcharge_pump_pct", 0.0, "drops pump surcharge after tariff deal", [s.last_delta("duty_pump_pct")])), 0),
                Option("keep_surcharge", "tariff_deal", "Keep surcharges as margin", lambda s: None, 0),
            ]
        if s.alloc.get("sea", 0) >= 3 and (s.tariff_contingency or policy == "as_planned"):
            opts += [
                Option("shift_budget_us", "tariff_deal", "Revisit the spearhead: move €2M of the unspent budget to the US",
                       lambda s: _set(s, "alloc", {"sea": s.alloc["sea"] - 2, "us": s.alloc.get("us", 0) + 2},
                                      "moves €2M of the spearhead to the US after the tariff deal (proposal's revisit rule)",
                                      [s.last_delta("duty_pump_pct")]), 0),
                Option("stay_course", "tariff_deal", "Keep the spearhead as decided", lambda s: None, 0),
            ]
    if s.flags.get("incentive_change_requested") and not s.incentive_aligned:
        s.flags.setdefault("incentive_locked_notes", []).append(s.round)
    return opts


def _objective(s: WorldState) -> float:
    k = E.kpis(s)
    return k["revenue_2027_eur_m"] * 1e6 * 0.3 + sum(m for m, _ in s.us_eq_margin.values())


def project(s: WorldState, opt: Option) -> float:
    """Deterministic one-round look-ahead of an option (no actors)."""
    t = s.copy()
    opt.apply(t)
    r = min(4, t.round + 1)
    if r == t.round:
        return -opt.cost_eur
    t.round = r
    from counterplay.world.state import ROUNDS
    if any(o.shipped_on is None and not o.cancelled for o in t.orders):
        E.run_brno(t, ROUNDS[r - 1][1], ROUNDS[r - 1][2])
    E.settle_round(t, r)
    return _objective(t) - opt.cost_eur


def respond(s: WorldState, policy: str, early: bool = False) -> list[dict]:
    """Pick one option per issue according to the policy; return the log."""
    log = []
    opts = candidates(s, policy, early)
    issues = {}
    for o in opts:
        issues.setdefault(o.issue, []).append(o)
    for issue, group in issues.items():
        scored = [(project(s, o), o) for o in group]
        if policy == "as_planned":
            # Leadership sticks to adopted decisions unless the tripwire is visibly fired,
            # then takes the cheapest response that addresses it.
            keep = {"brno": "brno_hold", "price_protection": "refuse_pp", "renewals": "renewal_hold",
                    "tariff_deal": "keep_surcharge"}
            if issue == "brno" and s.round >= 1:
                pick = min((x for x in group if x.id != "brno_hold"), key=lambda o: o.cost_eur)
            elif issue == "renewals":
                pick = max(scored, key=lambda x: x[0])[1]
            elif issue == "tariff_deal":
                pick = max(scored, key=lambda x: x[0])[1]
            else:
                pick = next(o for o in group if o.id == keep.get(issue, group[-1].id))
        else:  # "fix": best projected value
            pick = max(scored, key=lambda x: x[0])[1]
        pick.apply(s)
        log.append({"round": s.round, "issue": issue, "picked": pick.id, "desc": pick.desc,
                    "alternatives": [{"id": o.id, "projected_value_eur": round(val)} for val, o in scored]})
    s.company_log.extend(log)
    return log
