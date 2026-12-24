# Agent rules

Shared rules for every coding agent in this repo (Claude Code, the Grok terminal, Grok Build). `CLAUDE.md` only imports this file, so edit the rules here.

## What this is

**This repository is frozen.** It is the archived `nd_*` fork of the North Dakota dam-safety QGIS suite, kept for reference. Development continues in `DWR_Plugins`. Don't start new work here; make the change in `DWR_Plugins` unless PierreD asks for a fix in this repo specifically.

## Build and test

- On the Windows PC, `python` and `python3` are Microsoft Store stubs that run nothing. Use `& "$HOME\miniforge3\python.exe"` in PowerShell wherever a command here says `python` or `python3`.
- QGIS-free checks: `python3 tools/ci_checks.py`, `python3 tools/test_ci_checks.py` and `python3 ND_Dam_Hazard_Helper/tests/test_fingerprint_vrt.py`. `ci_checks.py` needs a checkout with LF line endings (`git clone -c core.autocrlf=false`). With Git's CRLF conversion on, it reports many files that are fine, and 3 `nd_breach_runner` tests that check the damsuite file hashes fail.
- Plugin suites need a QGIS Python environment (on the PC, `C:\Workspaces\tools\qgispy.cmd` in place of `python`):
  - `python -m <plugin>.tests.run_tests` for `ND_Dam_Hazard_Helper`, `nd_breach_runner` and `nd_data_updater`.
  - Each `nd_dam_screening/tests/test_*.py` on its own; Python does not expand the `*`. In PowerShell: `Get-ChildItem nd_dam_screening\tests\test_*.py | ForEach-Object { C:\Workspaces\tools\qgispy.cmd $_.FullName; if ($LASTEXITCODE) { "FAILED $($_.Name)" } }`.
  - `python -X faulthandler tools/gui_lint.py`, which opens every window offscreen.
- CI runs these on Linux with `numpy<2`. On the PC some fail on unchanged code, so compare with a clean checkout that has the same line endings, and let CI decide:
  - `nd_breach_runner`, about 18: 12 HEC-RAS geometry tests stop at `np.cross`, because `qgispy.cmd` has NumPy 2 (they check nothing after that line), 3 from CRLF files, and 3 from Windows itself (open files that cannot be deleted, a different error for a file that is not a program). From Git Bash the macOS installer tests fail too; from PowerShell they are skipped.
  - `ND_Dam_Hazard_Helper`, 2: a path separator and a tick-box width.
  - `nd_dam_screening`: `test_nid_clip_0221.py` and `test_pack_0220.py` (path separators), and about every second run `test_popup.py`, at `changed_inputs(WM, "3") == ["DAMS"]` (file-date rounding).
  - `gui_lint.py` cannot start without permission to create symlinks (WinError 1314).

## Branches and pull requests

- Never commit to `main` or push to it. Every change lands through a pull request that PierreD reviews. Don't merge pull requests yourself.
- The folder you are working in picks your branch prefix:
  - `C:\Workspaces\agents\claude\...` uses `claude/<task>`
  - `C:\Workspaces\agents\grok-bot\...` uses `grok-bot/<task>`
  - `C:\Workspaces\agents\grok-build\...` uses `grok-build/<task>`
  - Cloud Grok Build sessions keep the `cursor/...` branch names they are given.
- Start each task from fresh `main`: `git fetch origin` then `git switch -c <prefix>/<task> origin/main`.
- Push when a piece of work is done: `git push -u origin <branch>`. Work that is only on the PC is not backed up.
- Stay in your own folder. Don't edit `C:\Workspaces\localrepo` (it stays on `main` as the source for the worktrees) or another agent's folder.

## Hygiene

- Don't commit secrets, credentials, build output, or `__pycache__` / `.pyc` files.
- Run the tests that cover what you changed before you push, and say in the pull request what you ran.
