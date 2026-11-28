"""The paired what-if and the sensitivity analysis rely on exact replay of saved runs."""
import pytest

from counterplay.engine.compare import load_runs
from counterplay.engine.round import load_moves, replay_runs


@pytest.mark.parametrize("move", ["M1", "M4"])
def test_replay_reproduces_saved_runs(move):
    saved = [r for r in load_runs("main") if r["move"] == move]
    if not saved:
        pytest.skip("no saved runs")
    again = replay_runs(saved, load_moves()[move])
    for a, b in zip(saved, again):
        assert a["kpis"]["revenue_2027_eur_m"] == pytest.approx(b["kpis"]["revenue_2027_eur_m"], abs=1e-6)
        assert a["kpis"]["orders_slipped"] == b["kpis"]["orders_slipped"]


def test_lower_surcharge_is_a_mechanical_tradeoff():
    saved = [r for r in load_runs("main") if r["move"] == "M1"]
    if not saved:
        pytest.skip("no saved runs")
    mv = {**load_moves()["M1"], "surcharge_pct": 8, "tariff_response": "surcharge"}
    var = replay_runs(saved, mv)
    import numpy as np
    for a, b in zip(saved, var):
        assert b["kpis"]["us_equipment_margin_pct"] < a["kpis"]["us_equipment_margin_pct"]  # always less margin
    # renewals improve on the median; a single run can be path-dependent (a higher rate means the
    # company never triggers its renewal-discount response), so we do not assert it per run
    d = [b["kpis"]["renewal_rate_pct"] - a["kpis"]["renewal_rate_pct"] for a, b in zip(saved, var)]
    assert np.median(d) > 0
