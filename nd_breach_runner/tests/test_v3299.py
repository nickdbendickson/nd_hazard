"""3.29.9 (audit #102): shared damsuite loss.estimate() with a signed-off rate table that lacks a
(severity, warning band) cell. The statement `total = None if total is None else total` was a
no-op, so the missing cell's PAR was silently dropped from the fatality total while the result
still reported a number with rates_ok=True - an under-count presented as a complete estimate.
Now the total is None (not estimated) as the docstring promises, and the report line says so.
The Runner (core/lifeloss.status_text) and the Helper already pass rates=None for a partial
table, so only a direct caller of LOSS.estimate / both_times saw the number. Synthetic rows."""
from nd_breach_runner.damsuite import loss as LO
from nd_breach_runner.tests.registry import test

# two flooded structures in two different (severity, band) cells, 10 people each at night
ROWS = [{"depth_ft": 12.0, "velocity_fts": 6.0, "arrival_min": 120.0, "pop2amu65": 10},
        {"depth_ft": 2.0, "velocity_fts": 0.2, "arrival_min": 5.0, "pop2amu65": 10}]


def _cells():
    a = (LO.severity(12.0, 6.0), LO.warning_band(120.0))
    b = (LO.severity(2.0, 0.2), LO.warning_band(5.0))
    assert a[0] and b[0] and a != b, (a, b)
    return a, b


@test
def v3299_a_rate_table_missing_a_cell_gives_no_fatality_total():
    a, b = _cells()
    partial = {"signed_off_by": "An Engineer", "source": "test",
               "rates": {"{}/{}".format(*a): 0.1}}          # cell b has no rate
    est = LO.estimate(ROWS, "night", partial)
    assert est["rates_ok"] is True and est["par"] == 20.0 and est["wet"] == 2
    assert est["cells"][a]["fatalities"] == 1.0 and est["cells"][a]["rate"] == 0.1
    assert est["cells"][b]["fatalities"] is None and est["cells"][b]["rate"] is None
    # the whole-estimate total is NOT a number: one cell's people were never rated
    assert est["fatalities"] is None, est["fatalities"]
    text = "\n".join(LO.estimate_text(est))
    assert "loss of life: not estimated" in text, text
    assert "loss of life (signed-off rates)" not in text, text
    both = LO.both_times(ROWS, partial)
    assert both["day"]["fatalities"] is None and both["night"]["fatalities"] is None


@test
def v3299_a_complete_rate_table_still_gives_the_sum():
    a, b = _cells()
    full = {"signed_off_by": "An Engineer",
            "rates": {"{}/{}".format(*a): 0.1, "{}/{}".format(*b): 0.02}}
    est = LO.estimate(ROWS, "night", full)
    assert est["rates_ok"] is True
    assert abs(est["fatalities"] - (10 * 0.1 + 10 * 0.02)) < 1e-9, est["fatalities"]
    assert est["cells"][a]["fatalities"] == 1.0 and abs(est["cells"][b]["fatalities"] - 0.2) < 1e-9
    assert "loss of life (signed-off rates): 1.2" in "\n".join(LO.estimate_text(est))
    # no table / unsigned table: not estimated, as before
    assert LO.estimate(ROWS, "night", None)["fatalities"] is None
    assert LO.estimate(ROWS, "night", {"rates": {"{}/{}".format(*a): 0.1}})["fatalities"] is None
