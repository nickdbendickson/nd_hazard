"""3.29.9: NGVD29 -> NAVD88 for a breach run's dam elevations (damsuite.vdatum).

The DEM is NAVD88. The dam elevations a run takes from dam.json, the inventory (a batch layer
field) or a typed parameter - top of dam, PMF maximum pool, breach bottom, normal pool, the
pool-elevation failure trigger, the spillway rating and the outlet inverts - are shifted from
NGVD29 to NAVD88 with VERTCON at the dam point unless their datum is stated as NAVD88 (or "DEM":
read from the DEM). The source datum is what the caller states (st.elev_datum_stated: the
batch / cascade layer's datum field F_DATUM), else dam.json's top_of_dam_datum for the record's
OWN values - the top of dam when the run took it from the record or when a given top / normal
pool equals the record's (stated_for_run; a layer, typed or configuration value that differs
is not described by it) - and the run setting st.elev_datum (the tools' ELEV_DATUM parameter,
CLI model.elev_datum, the NDBREACH_ELEV_DATUM environment variable: "auto" | "NAVD88" |
"NGVD29" | "local") overrides it. Nothing stated - a typed TOP_FT included, as DamSafety
Runner treats it: NGVD29 is assumed, with a warning (PierreD 2026-10-28, damsuite/vdatum.py).

Not shifted: a top of dam read from the DEM (none given, or filled from the DEM before the run
and marked dam._top_from_dem by workflow.preview / the cascade; top_from_dem()), anything
in metres from the DEM, and the 0 - 500 ft local band (vdatum.is_local_elev): such a value is
used as given and flagged for review. A local record (stated / chosen "local", or a top of dam /
pool in the 0 - 500 ft band) is not datum-converted either: this release has no DEM tie - a local
top of dam recorded in dam.json is already dropped by damjson.fill and estimated from the DEM -
so the record says "tie not applied" and the values are listed as given.

apply() runs once per run: st.vertical_datum holds the record afterwards, the dam and the flood
inputs are marked shifted (the dam also keeps the record, dam._vdatum_rec, so a case built from
a copy of the settings taken before the base run - sensitivity, probabilistic, nested - gets
the same record), and a second call returns the record unchanged (no double shift). A run with
no dam elevation to shift (top of dam from the DEM, nothing else given) records source NAVD88,
how "DEM", applied False. workflow._run_dam_once calls
it before the DEM crest checks, writes vdatum.public(record) into run_report.json
["vertical_datum"], report_lines() into run_report.md and the record into dam.json (extra
"vertical_datum", damjson_values tags a converted top of dam "NAVD88 ft"), which is what
core/hecras_model (the HEC-RAS notes) and ND Dam Hazard (pipeline.datum_lines) read.
Ported in reduced form from DamSafety Runner core/vdatum_run.py (DWR_Plugins).

Pure Python + the vendored damsuite; no QGIS. GDAL (osr) is used only to turn the dam point
into lon / lat when the dam record has none."""
import os

from ..damsuite import vdatum as VD

FT = VD.FT
ENV_DATUM = "NDBREACH_ELEV_DATUM"
# the run's elevation fields, for the record
DAM_FIELDS = (("top_of_dam_ft", "Top of dam"), ("pmf_max_wse_ft", "PMF maximum pool"),
              ("breach_bottom_ft", "Breach bottom"))
NO_TIE = ("not applied: this release has no DEM tie for a local datum - the local values are "
          "used as given (a local top of dam recorded in dam.json is dropped by damjson.fill "
          "and the crest estimated from the DEM); check them against the DEM")


def top_from_dem(dam):
    """True when the dam's top of dam is the DEM's (NAVD88 already): none given (the run fills it
    from the DEM crest), or filled from the DEM before the run and marked dam._top_from_dem -
    workflow.preview (the nested tool, the estimate and the wizard run the same dam object),
    cascade.run_cascade's fill, a proposed embankment's crest."""
    return getattr(dam, "top_of_dam_ft", None) is None or \
        bool(getattr(dam, "_top_from_dem", False))


def stated_from_record(rec):
    """The datum text dam.json states for its elevations (top_of_dam_datum), "" when none.
    (Review of 3.29.9: a top of dam this plugin wrote without a datum is no longer read as
    "DEM" / NAVD88 - releases before 3.29.9 wrote the batch layer's and the typed inventory
    values that way, and their datum is as unknown as any other unstated value.)"""
    if rec is None:
        return ""
    return str(rec.get("top_of_dam_datum") or "").strip()


def _same(a, b):
    try:
        return abs(float(a) - float(b)) <= 5e-4
    except (TypeError, ValueError):
        return False


def stated_for_run(rec, dam, st):
    """(datum text, note) for a run from dam.json: the record's datum describes the record's OWN
    elevations, so it is taken when the run's top of dam came from the record
    (st.dam_record["top_source"] == "record") or when a given top of dam / normal pool equals
    the record's (the same value, e.g. the inventory value in both). A value from the layer,
    the configuration or a typed parameter that differs from the record's is not described by
    it: "" (not stated: NGVD29 assumed, with the warning). Review of 3.29.9: a run writes its
    NAVD88 result into dam.json tagged "NAVD88 ft", so applying that tag to the same NGVD29
    input the next time would leave it unshifted - two identical runs disagreed by the whole
    offset, and the second one silently had the defect #101 fixed."""
    d = stated_from_record(rec)
    if not d:
        return "", ""
    if (getattr(st, "dam_record", None) or {}).get("top_source") == "record":
        return d, ""
    same, given = [], []
    top = getattr(dam, "top_of_dam_ft", None)
    if top is not None and not top_from_dem(dam):
        given.append("top of dam {:.2f} ft".format(float(top)))
        if _same(top, rec.get("top_of_dam_ft")):
            same.append("top of dam")
    fl = getattr(st, "flood", None)
    pool = getattr(fl, "normal_pool_ft", None) if fl is not None else None
    if pool is not None:
        given.append("normal pool {:.2f} ft".format(float(pool)))
        if _same(pool, rec.get("normal_pool_ft")):
            same.append("normal pool")
    if same:
        return d, ("dam.json's datum {!r} is taken for this run's {}: the same value as the "
                   "record's.".format(d, " and ".join(same)))
    if not given:
        return "", ""
    return "", ("dam.json's datum {!r} describes the record's own elevations (top of dam {}), "
                "not the {} given to this run; the given value's datum is not stated.".format(
                    d, rec.get("top_of_dam_ft"), " and ".join(given)))


def _conv(v, rec, key):
    """v (ft) on NAVD88 under rec. A key converted already (another copy of the same dam or
    flood inputs) is recognised by its value: the NAVD88 value stays, the source value gets
    the recorded result; any other value is shifted without changing the record."""
    f = (rec.get("fields") or {}).get(key)
    if f is None:
        return VD.convert_ft(v, rec, key)
    if abs(float(v) - f["_navd88"]) < 1e-6:
        return float(v)
    if abs(float(v) - f["source"]) < 5e-4:
        return f["_navd88"]
    if VD.is_local_elev(v):                 # 0 - 500 ft is local - never shifted
        return float(v)
    return float(v) + (float(rec.get("_shift_m", 0.0)) / FT if rec.get("applied") else 0.0)


def run_values(dam, st, top_is_dem=False):
    """{key: ft} of the run's dam elevations, as given (for vdatum.plan's 0 - 500 ft rule)."""
    out = {}
    for name, _label in DAM_FIELDS:
        if name == "top_of_dam_ft" and top_is_dem:
            continue
        v = getattr(dam, name, None)
        if v is not None:
            out[name] = float(v)
    fl = getattr(st, "flood", None)
    if fl is not None:
        if fl.normal_pool_ft is not None:
            out["normal_pool_ft"] = float(fl.normal_pool_ft)
        if fl.trigger == "wse" and fl.trigger_value is not None:
            out["trigger_wse_ft"] = float(fl.trigger_value)
    return out


def _override(st):
    """The run's datum choice: st.elev_datum, else the environment, else auto."""
    o = getattr(st, "elev_datum", None)
    if o in (None, "", VD.AUTO):
        o = os.environ.get(ENV_DATUM, "") or VD.AUTO
    return o


def apply(dam, st, lon, lat, stated=None, override=None, top_is_dem=False, log=None):
    """Shift the run's dam elevations to NAVD88 in place; returns the record (vdatum.plan +
    "fields"), kept in st.vertical_datum. stated / override default to st.elev_datum_stated /
    st.elev_datum (or NDBREACH_ELEV_DATUM). Never raises, never converts twice: the dam and the
    flood inputs are marked once shifted, and a value already listed in the record is
    recognised (see _conv)."""
    log = log or (lambda m: None)
    rec = getattr(st, "vertical_datum", None)
    if rec is None and getattr(dam, "_vdatum_done", False):
        # the dam was converted under another copy of the settings - the sensitivity,
        # probabilistic and nested tools build their case settings from the settings as they
        # were BEFORE the base run (vertical_datum None) - so that run's record is this run's
        # too: the values are the same shifted values (review of 3.29.9, finding 3: planning
        # afresh gave an empty "nothing to shift" record and a false HEC-RAS warning)
        prev = getattr(dam, "_vdatum_rec", None)
        if prev is not None and prev.get("dam_id") == getattr(dam, "dam_id", None):
            rec = prev
            st.vertical_datum = rec
    fresh = rec is None
    if fresh:
        if stated is None:
            stated = getattr(dam, "elev_datum_stated", None) or \
                getattr(st, "elev_datum_stated", "") or ""
        if override is None:
            override = _override(st)
        try:
            rec = VD.plan(lon, lat, stated, override, values=run_values(dam, st, top_is_dem))
        except Exception as e:                          # noqa - never stop a run for this
            rec = {"target": VD.TARGET, "source_datum": "", "how": "", "stated": stated,
                   "override": VD.mode(override), "lon": lon, "lat": lat, "shift_m": 0.0,
                   "shift_ft": 0.0, "method": "none (error: {})".format(e), "applied": False,
                   "fields": {}, "warnings": ["The datum check failed ({}): the elevations "
                                              "are used as given.".format(e)]}
        rec["dam_id"] = getattr(dam, "dam_id", None)
        if rec.get("local"):
            # no DEM tie in this release: the values stay as given, and the record says so
            rec["tie"] = NO_TIE
    own = getattr(dam, "dam_id", None) == rec.get("dam_id")
    if not getattr(dam, "_vdatum_done", False):
        for name, _label in DAM_FIELDS:
            if name == "top_of_dam_ft" and top_is_dem:
                continue
            v = getattr(dam, name, None)
            if v is not None:
                key = name if own else "{}:{}".format(dam.dam_id, name)
                setattr(dam, name, _conv(v, rec, key))
        try:
            dam._vdatum_done = True
            if own:
                dam._vdatum_rec = rec        # for a later copy of the settings (see above)
        except Exception:                               # noqa - a frozen dataclass
            pass
    fl = getattr(st, "flood", None)
    if fl is not None and not getattr(fl, "_vdatum_done", False):
        if fl.normal_pool_ft is not None:
            fl.normal_pool_ft = _conv(fl.normal_pool_ft, rec, "normal_pool_ft")
        if fl.trigger == "wse" and fl.trigger_value is not None:
            fl.trigger_value = _conv(fl.trigger_value, rec, "trigger_wse_ft")
        sp = getattr(fl, "spillway", None)
        if sp is not None and len(sp.elev_m):
            _conv(float(sp.elev_m[0]) / FT, rec, "spillway_rating_first_row_ft")
            if rec.get("applied") and not VD.is_local_elev(float(sp.elev_m[0]) / FT):
                sp.elev_m = sp.elev_m + float(rec["_shift_m"])
        for c in getattr(fl, "outlets", None) or []:
            c.invert_m = _conv(c.invert_m / FT, rec,
                               "outlet_{}_invert_ft".format(c.name)) * FT
        try:
            fl._vdatum_done = True
        except Exception:                               # noqa
            pass
    if top_is_dem and own:
        rec["top_of_dam_from_dem"] = True
    if fresh:
        band = sorted(k for k, e in (rec.get("fields") or {}).items()
                      if e.get("local_elev") and not rec.get("local"))
        if band:
            # a 0 - 500 ft value in a record whose top of dam is real: never shifted, no DEM
            # tie here - used as given and named, so a reviewer sees it
            for k in band:
                rec["fields"][k]["note"] = "0 - 500 ft local band: used as given (no DEM tie)"
            rec.update(review=True, review_reason="0 - 500 ft value(s) used as given: " +
                       ", ".join(band))
            rec.setdefault("warnings", []).append(
                "REVIEW: elevation(s) between 0 and 500 ft are on a local datum but this release "
                "has no DEM tie; they are NOT converted and are used as given: {}. Check them "
                "before using this run.".format(", ".join(band)))
        if not rec.get("fields"):
            # no dam elevation in this run (top of dam from the DEM, no flood elevations):
            # nothing to shift, so no "NGVD29 assumed" warning. The run's elevations ARE
            # NAVD88 (the DEM's), so the record says so: a source_datum of NGVD29 here made
            # hecras_model warn "the run's elevations were not shifted to NAVD88" and the
            # summary say "Source datum: NGVD29 (NOT STATED - assumed)" for every run whose
            # top of dam is estimated from the DEM (review of 3.29.9, finding 4; DamSafety
            # Runner's vdatum_run / hecras_model share that record and consumer)
            rec["warnings"] = [w for w in rec.get("warnings") or []
                               if "assumed" not in w and "could not be converted" not in w]
            rec.update(applied=False, source_datum=VD.NAVD88, how="DEM",
                       method="none (no dam elevation given: all from the NAVD88 DEM)")
        st.vertical_datum = rec
        for line in VD.summary_lines(rec):
            log("Elevation datum: " + line)
    return rec


def lonlat_of(st, dam_xy=None, work_srs=None):
    """(lon, lat) of the dam: st.dam_record's point, else dam_xy in `work_srs` through GDAL's
    osr (None when neither is there)."""
    pt = (getattr(st, "dam_record", None) or {}).get("point") or {}
    lon, lat = pt.get("lon"), pt.get("lat")
    if isinstance(lon, (int, float)) and isinstance(lat, (int, float)):
        return float(lon), float(lat)
    if dam_xy is None or not work_srs:
        return None
    try:
        from osgeo import osr
        src = osr.SpatialReference()
        if str(work_srs).upper().startswith("EPSG:"):
            src.ImportFromEPSG(int(str(work_srs).split(":")[1]))
        else:
            src.SetFromUserInput(str(work_srs))
        dst = osr.SpatialReference()
        dst.ImportFromEPSG(4326)
        for s in (src, dst):
            if hasattr(s, "SetAxisMappingStrategy"):
                s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
        x, y, _z = osr.CoordinateTransformation(src, dst).TransformPoint(
            float(dam_xy[0]), float(dam_xy[1]))
        return float(x), float(y)
    except Exception:                                   # noqa
        return None


def report_lines(rec):
    """Markdown lines for run_report.md."""
    if not rec:
        return []
    return ["## Elevation datum (NAVD88)", ""] + ["- " + x for x in VD.summary_lines(rec)] + [""]


def damjson_values(rec, values, record=None):
    """The dam.json values of a run after a datum shift: a converted top of dam / normal pool
    is written with top_of_dam_datum "NAVD88 ft" (so no later run shifts it again) only when
    the record has no top of dam, normal pool or datum yet; otherwise they are left out (the
    record keeps its own values in their datum). Returns (values, note)."""
    if not rec or not (rec.get("applied") or rec.get("source_datum") == VD.NAVD88):
        return values, ""
    keys = ("top_of_dam_ft", "normal_pool_ft")
    mine = [k for k in keys if k in values and k in (rec.get("fields") or {})]
    if not mine:
        return values, ""
    has = record is not None and any(record.get(k) not in (None, "")
                                     for k in keys + ("top_of_dam_datum",))
    out = dict(values)
    if has:
        for k in mine:
            out.pop(k, None)
        return out, ("dam.json keeps its own {} (datum {}); this run's NAVD88 values are in "
                     "vertical_datum.".format(" and ".join(mine),
                                              record.get("top_of_dam_datum") or "not stated"))
    if not out.get("top_of_dam_datum"):
        out["top_of_dam_datum"] = VD.NAVD88_TAG
    return out, ""
