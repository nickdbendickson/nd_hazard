# ND Dam Suite (nd_hazard) — archived fork

**This repository is frozen.** Development of the North Dakota dam-safety QGIS plugin suite
continues in one place:

> **https://github.com/nickdbendickson/DWR_Plugins** (the `DamSafety_*` plugins)

The two repositories were forks of the same suite (same `damsuite/` shared package, same tools, the
same fixes applied twice). Keeping both meant every change had to land in both and, as the Oct‑15
audit (`docs/Audit_DWR_vs_nd_hazard.md` over there) showed, fixes were lost in one fork or the
other. As of 2026‑11‑07 the DamSafety line is the product; this `nd_*`-branded line is kept only
for reference and for anyone who still has the ND set installed.

## What is here

| Plugin (last version) | Successor in DWR_Plugins |
|---|---|
| ND Dam Hazard Classification Helper 2.35.19 | DamSafety Hazard |
| ND Dam Breach Runner 3.29.7 | DamSafety Runner |
| ND Dam Breach Screening 0.33.16 | DamSafety Screening |
| ND Data Updater 1.8.1 | DamSafety Data (+ DamSafety Setup) |

The final state of `main` is tagged **`archive/nd-plugins-2026-11-07`**. The last built zips are in
`releases/1.30/` (see `releases/1.30/RELEASE_NOTES.md`).

**Changes on `main` after the 2026-11-07 archive** (no new releases built; note: the `archive/nd-plugins-2026-11-07` tag named above is not on GitHub as of 2026-11-18): audit batch 2 (#80, 2026-11-08: Runner 3.29.7,
Helper 2.35.19, Screening 0.33.16), and a security fix without a version bump (#82, 2026-11-17): the Helper's
DSS-WISE package import (`ND_Dam_Hazard_Helper/dsswise.py`) now caps extraction (4 GiB per entry, 20 GiB per
package, 10,000 entries, nested zips at most 3 deep, one budget for the whole tree, counted on the bytes actually
written) and skips symlink members, on top of the existing path-traversal guard. Real packages import as before.
Runner 3.29.8 and Screening 0.33.17 (2026-12-01) catch `core/nd_hazard.py` and `damsuite/tm11_curves.py` up to
DamSafety (`nd_hazard` 1.4.2, DWR_Plugins main `f307543`). A published class can move, to match DamSafety Hazard.
The Helper stays 2.35.19. Runner 3.29.9, Screening 0.33.18 and Helper 2.35.20 (2026-12-20) carry the
adversarial-audit fixes #101 (the Runner applies and records the NGVD29 -> NAVD88 shift, with an ELEV_DATUM
parameter and a batch / cascade F_DATUM field to state the datum; RESULT CHANGE for dams whose elevations are
NGVD29 or unstated, typed and layer values included), #102 (shared loss.py: a partial rate table gives no fatality total) and
#103 (Screening arrival sampler floors the cell index); see each plugin's changelog.

## If you still run the ND set

- It keeps working as installed; nothing here is removed.
- The ND and DamSafety sets register the same Processing ids, so keep them in **separate QGIS
  profiles** (as the release notes say) while you move over.
- To move over: install the DamSafety plugins from the DWR_Plugins releases (or its QGIS plugin
  repository once published), point DamSafety Setup at the same suite data folder, and your dam
  folders, offline packs and `dam.json` files are read as before (the pack format and `dam.json`
  schema are shared).
- Bugs and requests go to the DWR_Plugins issue tracker, not here.

## Developers

Anything still unique to this fork that the DamSafety line lacks was listed in the Oct‑15 audit
("DWR is genuinely ahead on…" and the reverse list). Port from the tag, not from `main`, so the
source is immutable. The CI here (`.github/workflows/ci.yml`) is left in place so the archived tree
still proves its own gate, but no new work should be merged.
