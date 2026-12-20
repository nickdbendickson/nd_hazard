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


# ============================================================ audit #101: NGVD29 -> NAVD88
# The Runner never applied the VERTCON shift the suite documents (damsuite/vdatum.py) and
# never wrote report["vertical_datum"], so hecras_model's datum notes and the Helper's
# datum_lines stayed silent. core/vdatum_run.py (reduced from DamSafety Runner) now runs in
# workflow._run_dam_once before the DEM crest check, for every caller.
def _datum_run(folder, dam=None, **k):
    import json
    from nd_breach_runner.tests.test_v320 import _settings, _run
    st = _settings()
    for a, v in k.items():
        setattr(st, a, v)
    r = _run(folder, st, dam)
    rep = json.load(open(r.report_json, encoding="utf-8"))
    return r, rep, st


def _record(folder, **fields):
    import os
    from nd_breach_runner.damsuite import dam_record as dr
    os.makedirs(folder, exist_ok=True)
    rec = dr.DamRecord(folder)
    rec.set_many(fields, "ndhazard", "2.35.19")
    rec.save()
    return rec


POINT = {"lon": -97.9, "lat": 46.9}          # inside the bundled ND VERTCON clip


@test
def v3299_ngvd29_dam_json_datum_is_shifted_recorded_and_reported():
    import os
    import shutil
    from nd_breach_runner.core import hecras_model as hm
    from nd_breach_runner.damsuite import dam_record as dr
    from nd_breach_runner.damsuite import vdatum as VD
    from nd_breach_runner.tests.test_v320 import _dam, _tmp
    d = _tmp()
    try:
        folder = os.path.join(d, "T1")
        _record(folder, top_of_dam_ft=1850.0, top_of_dam_datum="NGVD29 ft", height_ft=25.0)
        r, rep, st = _datum_run(folder, dam_record={"read": [], "top_source": "record",
                                                    "point": dict(POINT)})
        vd = rep["vertical_datum"]
        shift_ft = VD.grid_shift_m(POINT["lon"], POINT["lat"]) / VD.FT
        assert 0.5 < shift_ft < 2.5, shift_ft                 # the ND NGVD29 / NAVD88 offset
        assert vd["applied"] is True and vd["source_datum"] == "NGVD29" and vd["how"] == "stated"
        assert abs(vd["shift_ft"] - round(shift_ft, 3)) < 1e-9, vd
        assert vd["fields"]["top_of_dam_ft"]["source"] == 1850.0
        assert abs(vd["fields"]["top_of_dam_ft"]["navd88"] - (1850.0 + shift_ft)) < 1e-3
        # the model ran on the shifted top of dam (report["dam"] is what the run used)
        assert abs(rep["dam"]["top_of_dam_ft"] - (1850.0 + shift_ft)) < 1e-6, rep["dam"]
        assert "_navd88" not in vd["fields"]["top_of_dam_ft"]              # public record
        # the markdown report and dam.json carry the record; the record's own NGVD29 value is kept
        md = open(r.report_md, encoding="utf-8").read()
        assert "## Elevation datum (NAVD88)" in md and "Shift NGVD29 -> NAVD88" in md, md
        rec = dr.load(folder)
        assert rec.extra["vertical_datum"]["applied"] is True
        assert rec.get("top_of_dam_ft") == 1850.0 and rec.get("top_of_dam_datum") == "NGVD29 ft"
        # ... and the HEC-RAS notes, keyed on that record, now say so
        _, _, _, notes = hm.breach_values(_dam(), {"vertical_datum": vd}, hm.Units(False), 2000.0)
        assert any(n.startswith("Breach elevations are NAVD88") for n in notes), notes
        assert not any("were not shifted" in n for n in notes), notes
    finally:
        shutil.rmtree(d, ignore_errors=True)


@test
def v3299_navd88_stated_or_chosen_is_used_as_given():
    import os
    import shutil
    from nd_breach_runner.tests.test_v320 import _tmp
    d = _tmp()
    try:
        _, rep, _ = _datum_run(os.path.join(d, "A"), elev_datum_stated="NAVD88 ft",
                               dam_record={"read": [], "point": dict(POINT)})
        vd = rep["vertical_datum"]
        assert vd["applied"] is False and vd["source_datum"] == "NAVD88"
        assert vd["method"].startswith("none (NAVD88") and rep["dam"]["top_of_dam_ft"] == 1850.0
        assert not any("NGVD29" in w for w in rep["warnings"]), rep["warnings"]
        # the run setting overrides a stated NGVD29 (and the environment variable sets it)
        _, rep, _ = _datum_run(os.path.join(d, "B"), elev_datum_stated="NGVD29 ft",
                               elev_datum="NAVD88", dam_record={"read": [], "point": dict(POINT)})
        assert rep["vertical_datum"]["applied"] is False and rep["dam"]["top_of_dam_ft"] == 1850.0
        assert rep["vertical_datum"]["how"] == "override"
        os.environ["NDBREACH_ELEV_DATUM"] = "NAVD88"
        try:
            _, rep, _ = _datum_run(os.path.join(d, "C"), elev_datum_stated="NGVD29 ft",
                                   dam_record={"read": [], "point": dict(POINT)})
        finally:
            del os.environ["NDBREACH_ELEV_DATUM"]
        assert rep["vertical_datum"]["applied"] is False and rep["dam"]["top_of_dam_ft"] == 1850.0
    finally:
        shutil.rmtree(d, ignore_errors=True)


@test
def v3299_nothing_stated_assumes_ngvd29_with_a_warning():
    import os
    import shutil
    from nd_breach_runner.damsuite import vdatum as VD
    from nd_breach_runner.tests.test_v320 import _tmp
    d = _tmp()
    try:
        _, rep, _ = _datum_run(os.path.join(d, "T1"), dam_record={"read": [], "point": dict(POINT)})
        vd = rep["vertical_datum"]
        assert vd["applied"] is True and vd["how"] == "assumed" and vd["source_datum"] == "NGVD29"
        shift_ft = VD.grid_shift_m(POINT["lon"], POINT["lat"]) / VD.FT
        assert abs(rep["dam"]["top_of_dam_ft"] - (1850.0 + shift_ft)) < 1e-6
        assert any("NGVD29 was assumed" in w for w in rep["warnings"]), rep["warnings"]
    finally:
        shutil.rmtree(d, ignore_errors=True)


@test
def v3299_no_dam_point_leaves_the_values_with_a_visible_warning():
    """No lon / lat (no record point, the synthetic writer has no CRS): nothing can be shifted,
    and the report says so instead of staying silent."""
    import os
    import shutil
    from nd_breach_runner.tests.test_v320 import _tmp
    d = _tmp()
    try:
        r, rep, _ = _datum_run(os.path.join(d, "T1"), elev_datum_stated="NGVD29 ft")
        vd = rep["vertical_datum"]
        assert vd["applied"] is False and vd["method"].startswith("none (outside"), vd
        assert rep["dam"]["top_of_dam_ft"] == 1850.0
        assert any("could not be converted to NAVD88" in w for w in rep["warnings"]), rep["warnings"]
        md = open(r.report_md, encoding="utf-8").read()
        assert "## Elevation datum (NAVD88)" in md and "No shift applied" in md, md
    finally:
        shutil.rmtree(d, ignore_errors=True)


@test
def v3299_a_top_of_dam_from_the_dem_is_not_shifted():
    import os
    import shutil
    from nd_breach_runner.tests.test_v320 import _dam, _tmp
    d = _tmp()
    try:
        _, rep, _ = _datum_run(os.path.join(d, "T1"), dam=_dam(top_of_dam_ft=None),
                               dam_record={"read": [], "point": dict(POINT)})
        vd = rep["vertical_datum"]
        assert vd["applied"] is False and vd.get("top_of_dam_from_dem") is True
        assert vd["method"].startswith("none (no dam elevation given"), vd
        assert abs(rep["dam"]["top_of_dam_ft"] - rep["dem_crest_ft"]) < 0.01, rep["dam"]
        assert not any("NGVD29 was assumed" in w for w in rep["warnings"]), rep["warnings"]
    finally:
        shutil.rmtree(d, ignore_errors=True)


@test
def v3299_the_cli_and_settings_know_the_datum_choice():
    from nd_breach_runner.core import workflow
    from nd_breach_runner.scripts import ndbreach_cli as cli
    st = workflow.RunSettings()
    assert st.elev_datum == "auto" and st.vertical_datum is None and st.elev_datum_stated is None
    assert "vertical_datum" not in st.as_dict() and "elev_datum_stated" not in st.as_dict()
    assert cli.MODEL_KEYS["elev_datum"][0] == "elev_datum"
    assert "NAVD88" in cli.MODEL_KEYS["elev_datum"][1][1]


# ================================================= review of the #101 fix (2026-12-20)
@test
def v3299_a_top_filled_from_the_dem_before_the_run_is_not_shifted():
    """Review finding 1: the nested tool (workflow.preview on the same dam object), the cascade
    (run_cascade's fill) and a proposed crest put the DEM crest into dam.top_of_dam_ft before
    run_dam; the datum step took it for an inventory (NGVD29) value and shifted it. Such a fill
    is marked dam._top_from_dem and is NAVD88 as given; dam.json gets it as a DEM estimate."""
    import copy
    import os
    import shutil
    from nd_breach_runner.core import damjson, workflow
    from nd_breach_runner.damsuite import dam_record as dr
    from nd_breach_runner.tests.synthetic import SyntheticTerrain
    from nd_breach_runner.tests.test_v320 import _dam, _settings, _tmp, fake_models
    d = _tmp()
    try:
        dam = _dam(top_of_dam_ft=None)
        st = _settings(dam_record={"read": [], "top_source": "parameter", "point": dict(POINT)})
        with fake_models():
            pv = workflow.preview(dam, (0.0, 0.0), copy.copy(st), SyntheticTerrain())
        assert pv.get("breach_occurs", True) and dam.top_of_dam_ft is not None
        assert getattr(dam, "_top_from_dem", False) is True
        folder = os.path.join(d, "N")
        _, rep, _ = _datum_run(folder, dam=dam, dam_record=dict(st.dam_record))
        vd = rep["vertical_datum"]
        assert vd["applied"] is False and vd.get("top_of_dam_from_dem") is True, vd
        assert "top_of_dam_ft" not in vd["fields"], vd["fields"]
        assert abs(rep["dam"]["top_of_dam_ft"] - rep["dem_crest_ft"]) < 0.5, rep["dam"]
        assert not any("NGVD29" in w for w in rep["warnings"]), rep["warnings"]
        # dam.json: this plugin's own DEM estimate, which the next run's fill drops again
        rec = dr.load(folder)
        assert rec.get("top_of_dam_datum") == damjson.DEM_ESTIMATE_DATUM, rec.get("top_of_dam_datum")
        assert damjson.fill({"TOP_FT": None}, rec)[0]["TOP_FT"] is None
        # the cascade's fill: a top marked as the DEM's is used as given, whatever the point says
        dam2 = _dam(top_of_dam_ft=1849.0)
        dam2._top_from_dem = True
        _, rep, _ = _datum_run(os.path.join(d, "C"), dam=dam2,
                               dam_record={"read": [], "point": dict(POINT)})
        assert rep["dam"]["top_of_dam_ft"] == 1849.0 and rep["vertical_datum"]["applied"] is False
        # an unmarked given top is still shifted (the inventory case)
        _, rep, _ = _datum_run(os.path.join(d, "G"), dam=_dam(top_of_dam_ft=1849.0),
                               dam_record={"read": [], "point": dict(POINT)})
        assert rep["vertical_datum"]["applied"] is True and rep["dam"]["top_of_dam_ft"] > 1849.5
    finally:
        shutil.rmtree(d, ignore_errors=True)


@test
def v3299_running_the_same_inputs_twice_gives_the_same_elevations():
    """Review finding 2: run 1 (top of dam 1850 from the layer / configuration, nothing stated)
    shifted it and wrote the NAVD88 result into dam.json tagged "NAVD88 ft"; run 2 read that
    tag for the layer's 1850 again and modelled it unshifted - identical inputs, results a
    full offset apart, no warning. dam.json's datum now describes dam.json's own values only."""
    import os
    import shutil
    from nd_breach_runner.damsuite import dam_record as dr
    from nd_breach_runner.tests.test_v320 import _dam, _tmp
    d = _tmp()
    try:
        folder = os.path.join(d, "T1")
        tops, recs = [], []
        for _ in (1, 2):             # a fresh dam and settings each time, as the batch / CLI do
            _, rep, _ = _datum_run(folder, dam=_dam(top_of_dam_ft=1850.0),
                                   dam_record={"read": [], "top_source": "parameter",
                                               "point": dict(POINT)})
            tops.append(rep["dam"]["top_of_dam_ft"])
            recs.append(rep["vertical_datum"])
            assert any("NGVD29 was assumed" in w for w in rep["warnings"]), rep["warnings"]
        assert abs(tops[0] - tops[1]) < 1e-6, tops
        assert recs[0]["applied"] is True and recs[1]["applied"] is True, recs
        assert recs[1]["how"] == "assumed" and recs[1]["stated"] == "", recs[1]
        rec = dr.load(folder)        # the record keeps the NAVD88 result of run 1
        assert rec.get("top_of_dam_datum") == "NAVD88 ft" and abs(rec.get("top_of_dam_ft") - tops[0]) < 1e-6
        # run 3 leaves TOP_FT empty: the record's own NAVD88 top is used as it is
        _, rep, _ = _datum_run(folder, dam=_dam(top_of_dam_ft=rec.get("top_of_dam_ft")),
                               dam_record={"read": [], "top_source": "record", "point": dict(POINT)})
        assert rep["vertical_datum"]["applied"] is False and rep["vertical_datum"]["how"] == "stated"
        assert abs(rep["dam"]["top_of_dam_ft"] - tops[0]) < 1e-6
    finally:
        shutil.rmtree(d, ignore_errors=True)


@test
def v3299_dam_json_datum_applies_to_dam_json_values_only():
    import os
    import shutil
    from nd_breach_runner.core import flood as floodmod, vdatum_run as vdrun, workflow
    from nd_breach_runner.damsuite import dam_record as dr
    from nd_breach_runner.tests.test_v320 import _dam, _tmp
    d = _tmp()
    try:
        folder = os.path.join(d, "T1")
        _record(folder, top_of_dam_ft=1850.0, top_of_dam_datum="NGVD29 ft", normal_pool_ft=1840.0)
        rec = dr.load(folder)
        st = workflow.RunSettings()
        # the top came from the record: its datum
        st.dam_record = {"top_source": "record"}
        assert vdrun.stated_for_run(rec, _dam(top_of_dam_ft=1850.0), st) == ("NGVD29 ft", "")
        # a given top equal to the record's: the same value, the record's datum (with a note)
        st.dam_record = {"top_source": "parameter"}
        s, n = vdrun.stated_for_run(rec, _dam(top_of_dam_ft=1850.0), st)
        assert s == "NGVD29 ft" and "same value" in n, (s, n)
        # a given top that differs: not stated (NGVD29 assumed later), with the reason
        s, n = vdrun.stated_for_run(rec, _dam(top_of_dam_ft=1851.27), st)
        assert s == "" and "not the top of dam 1851.27 ft given" in n, (s, n)
        # a top from the DEM and a normal pool equal to the record's: the pool is the record's
        st.flood = floodmod.FloodInputs.triangle(0.0, 1.0, 2.0, normal_pool_ft=1840.0)
        s, n = vdrun.stated_for_run(rec, _dam(top_of_dam_ft=None), st)
        assert s == "NGVD29 ft" and "normal pool" in n, (s, n)
        st.flood = None
        assert vdrun.stated_for_run(rec, _dam(top_of_dam_ft=None), st) == ("", "")
        # no datum in the record (also a top an earlier release wrote without one): not stated
        _record(os.path.join(d, "T2"), top_of_dam_ft=1850.0)
        rec2 = dr.load(os.path.join(d, "T2"))
        rec2.set("top_of_dam_ft", 1850.0, "ndbreach", "3.29.8", overwrite=True)
        assert vdrun.stated_from_record(rec2) == ""
        assert vdrun.stated_for_run(rec2, _dam(top_of_dam_ft=1850.0), st) == ("", "")
        assert vdrun.stated_for_run(None, _dam(), st) == ("", "")
    finally:
        shutil.rmtree(d, ignore_errors=True)


@test
def v3299_a_case_run_from_settings_copied_before_the_base_run_keeps_the_record():
    """Review finding 3: sensitivity._case_settings / probabilistic._settings_for / the nested
    tool copy the settings as they were before the base run (vertical_datum None); apply()
    then planned a fresh record for the already-shifted dam, found nothing to shift and wrote
    applied False / "no dam elevation given" with source NGVD29 - a misleading record and a
    false HEC-RAS "were not shifted" warning for a case run on the right (shifted) values."""
    import copy
    import os
    import shutil
    from nd_breach_runner.core import hecras_model as hm, sensitivity as sensmod
    from nd_breach_runner.tests.test_v320 import _dam, _settings, _run, _tmp
    import json
    d = _tmp()
    try:
        dam = _dam(top_of_dam_ft=1850.0)
        st = _settings(dam_record={"read": [], "point": dict(POINT)})
        base_st = copy.copy(st)                      # as sensitivity.run / probabilistic.run do
        base = _run(os.path.join(d, "base"), base_st, dam)
        rep = json.load(open(base.report_json, encoding="utf-8"))
        assert rep["vertical_datum"]["applied"] is True
        top = rep["dam"]["top_of_dam_ft"]
        assert top > 1850.5
        c = sensmod._case_settings(st, sensmod.Case("n x 1.3", sensmod.GROUP_N, n_factor=1.3),
                                   {}, dict(base.plan))
        assert c.vertical_datum is None and c.dam_record is None
        case = _run(os.path.join(d, "base", "Sensitivity", "case"), c, dam)
        rep = json.load(open(case.report_json, encoding="utf-8"))
        vd = rep["vertical_datum"]
        assert abs(rep["dam"]["top_of_dam_ft"] - top) < 1e-6, rep["dam"]     # shifted once
        assert vd["applied"] is True and vd["fields"]["top_of_dam_ft"]["source"] == 1850.0, vd
        assert vd["how"] == "assumed" and "no dam elevation given" not in vd["method"], vd
        _, _, _, notes = hm.breach_values(_dam(), {"vertical_datum": vd}, hm.Units(False), 2000.0)
        assert not any("were not shifted" in n for n in notes), notes
        assert any(n.startswith("Breach elevations are NAVD88") for n in notes), notes
        md = open(case.report_md, encoding="utf-8").read()
        assert "Shift NGVD29 -> NAVD88" in md and "No shift applied" not in md, md
        # a plain copy of the original settings (the nested tool's coarse run) does the same
        c2 = copy.copy(st)
        case2 = _run(os.path.join(d, "n2"), c2, dam)
        rep = json.load(open(case2.report_json, encoding="utf-8"))
        assert rep["vertical_datum"]["applied"] is True and abs(rep["dam"]["top_of_dam_ft"] - top) < 1e-6
    finally:
        shutil.rmtree(d, ignore_errors=True)


@test
def v3299_a_dem_top_run_records_navd88_and_the_hecras_notes_do_not_warn():
    """Review finding 4: the record of a run with no dam elevation to shift (top of dam from the
    DEM) kept source_datum NGVD29 with applied False, so hecras_model said "WARNING: the run's
    elevations were not shifted to NAVD88" and the summary "Source datum: NGVD29 (NOT STATED -
    assumed)" for the most common run. The elevations are the DEM's: the record says NAVD88."""
    import os
    import shutil
    from nd_breach_runner.core import hecras_model as hm
    from nd_breach_runner.damsuite import vdatum as VD
    from nd_breach_runner.tests.test_v320 import _dam, _tmp
    d = _tmp()
    try:
        _, rep, _ = _datum_run(os.path.join(d, "T1"), dam=_dam(top_of_dam_ft=None),
                               dam_record={"read": [], "point": dict(POINT)})
        vd = rep["vertical_datum"]
        assert vd["applied"] is False and vd["source_datum"] == "NAVD88" and vd["how"] == "DEM", vd
        assert vd["method"].startswith("none (no dam elevation given") and vd["fields"] == {}
        _, _, _, notes = hm.breach_values(_dam(), {"vertical_datum": vd}, hm.Units(False), 2000.0)
        assert not any("not shifted" in n or "NOT tied" in n for n in notes), notes
        assert "Source datum: NAVD88 (DEM)" in VD.summary_lines(vd)[0], VD.summary_lines(vd)
        # the same when a datum was stated but applies to nothing
        _, rep, _ = _datum_run(os.path.join(d, "T2"), dam=_dam(top_of_dam_ft=None),
                               elev_datum_stated="NGVD29 ft",
                               dam_record={"read": [], "point": dict(POINT)})
        vd = rep["vertical_datum"]
        assert vd["source_datum"] == "NAVD88" and vd["stated"] == "NGVD29 ft", vd
        assert not any("NGVD29" in w for w in rep["warnings"]), rep["warnings"]
    finally:
        shutil.rmtree(d, ignore_errors=True)


@test
def v3299_hecras_notes_say_a_local_datum_was_not_tied_when_it_was_not():
    """Review finding 5: for a local record the HEC-RAS note said the local datum "was tied to
    the NAVD88 DEM (DEM)", but this release has no DEM tie (vdatum_run.NO_TIE) - the local
    values are used as given and flagged. The note now warns; a tied record (DamSafety's,
    or an older run's without "tie") keeps the old wording."""
    from nd_breach_runner.core import hecras_model as hm, vdatum_run as vdrun, workflow
    from nd_breach_runner.tests.test_v320 import _dam
    st = workflow.RunSettings()
    st.elev_datum_stated = "local"
    dam = _dam(top_of_dam_ft=1850.0, pmf_max_wse_ft=1855.0)
    rec = vdrun.apply(dam, st, POINT["lon"], POINT["lat"], top_is_dem=True)
    assert rec.get("local") is True and str(rec.get("tie", "")).startswith("not applied")
    assert dam.pmf_max_wse_ft == 1855.0                           # as given, not converted
    _, _, _, notes = hm.breach_values(_dam(), {"vertical_datum": vdrun.VD.public(rec)},
                                      hm.Units(False), 2000.0)
    assert any(n.startswith("WARNING: the dam's local datum was NOT tied") for n in notes), notes
    assert not any("was tied to the NAVD88 DEM" in n for n in notes), notes
    tied = {"applied": False, "local": True, "source_datum": "local", "method": "DEM",
            "tie": "done", "local_offset_ft": 1.2}
    _, _, _, notes = hm.breach_values(_dam(), {"vertical_datum": tied}, hm.Units(False), 2000.0)
    assert any("local datum was tied to the NAVD88 DEM" in n for n in notes), notes
    review = dict(tied, tie="review", review=True, review_reason="no DEM crest")
    _, _, _, notes = hm.breach_values(_dam(), {"vertical_datum": review}, hm.Units(False), 2000.0)
    assert any("NOT tied to the NAVD88 DEM (no DEM crest)" in n for n in notes), notes


@test
def v3299_the_tools_take_the_elevation_datum_and_a_typed_top_is_not_declared_navd88():
    """Review finding 6: a top of dam typed into TOP_FT was declared "DEM" (NAVD88) on the
    strength of the parameter label, so the issue's own example (an engineer typing the DWR
    1071.15 NGVD29 crest) ran unshifted in the most-used tool. As the suite rule and
    DamSafety Runner: a typed value states no datum (NGVD29 assumed unless dam.json's datum is
    for that value), and the tools have ELEV_DATUM (run, sensitivity, nested, estimate, batch,
    cascade) and a batch / cascade F_DATUM field to state it."""
    import importlib
    import os
    import shutil
    from nd_breach_runner.tests import fake_qgis as fq
    from nd_breach_runner.tests.test_v320 import _tmp
    fq.install()
    import nd_breach_runner.algorithms as algs
    importlib.reload(algs)
    import nd_breach_runner.algorithms_nested as an
    importlib.reload(an)
    assert [d[0] for d in algs.ELEV_DATUMS] == ["auto", "NAVD88", "NGVD29", "local"]
    for cls in (algs.RunDamAlgorithm, algs.SensitivityAlgorithm, algs.EstimateAlgorithm,
                an.NestedRunAlgorithm, algs.BatchAlgorithm, algs.CascadeAlgorithm):
        a = cls()
        a.initAlgorithm()
        p = a.parameterDefinition("ELEV_DATUM")
        assert p is not None and p.args[0][1].startswith("NAVD88"), cls
        names = [d.name() for d in a.parameterDefinitions()]
        assert len(set(names)) == len(names), cls
        if cls in (algs.BatchAlgorithm, algs.CascadeAlgorithm):
            assert a.parameterDefinition("F_DATUM") is not None, cls
    assert ("F_DATUM", False) in [(k, n) for k, _d, n in algs.BATCH_FIELD_KEYS]
    a = algs.RunDamAlgorithm()
    a.initAlgorithm()
    desc = a.parameterDefinition("TOP_FT").description
    desc = desc() if callable(desc) else desc
    assert "NGVD29 -> NAVD88" in desc and "DEM datum" not in desc, desc
    ctx = fq.QgsProcessingContext()
    assert a.run_settings({}, ctx, need_models=False).elev_datum == "auto"
    assert a.run_settings({"ELEV_DATUM": 1}, ctx, need_models=False).elev_datum == "NAVD88"
    assert a.run_settings({"ELEV_DATUM": 2}, ctx, need_models=False).elev_datum == "NGVD29"
    # the layer's datum field: text, NULL / empty = none
    fld = {"F_DATUM": "datum"}
    assert algs._stated_datum({"datum": " NGVD29 ft "}, fld) == "NGVD29 ft"
    assert algs._stated_datum({"datum": "NULL"}, fld) is None
    assert algs._stated_datum({"datum": None}, fld) is None
    assert algs._stated_datum({"datum": "x"}, {}) is None
    d = _tmp()
    try:
        dam = a.dam_from_params({"DAM_ID": "ND1", "DAMS_FOLDER": d, "HEIGHT_FT": 20.0,
                                 "STORAGE_ACFT": 100.0, "TOP_FT": 1071.15}, ctx)
        assert dam.top_of_dam_ft == 1071.15
        assert "elev_datum_stated" not in a._rec_info and a._rec_info["top_source"] == "parameter"
        assert any("datum is not stated" in n for n in a._rec_info["read"]), a._rec_info
    finally:
        shutil.rmtree(d, ignore_errors=True)
