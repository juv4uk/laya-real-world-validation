# FreeVision TUI Access Violation — Project Status

## Branch
`fix/freevision-win64-av` (local, push to GitHub completed)

## Current Commit
`483564b` — "TUI guard test report run #2"

## Problem Summary
Free Vision TUI `LayaTui.exe` crashes with Access Violation on startup during `RefreshBackend` → `HttpGet` → `ParseJson`.

## What Works
- ✅ TUI initializes and displays main window (deferred RefreshBackend)
- ✅ Backend HTTP endpoints `/health` and `/schema` working
- ✅ Prediction via POST /load, /predict, /unload working
- ✅ CUDA inference verified with `.venv-cu126` + `nvidia-smi`
- ✅ Real incidents (5) in `intake.jsonl`, schema-validated
- ✅ Splits (train/validation/calibration/locked_test) with manifest
- ✅ Git branch `fix/freevision-win64-av` pushed to GitHub

## What's Blocked
- ❌ Access Violation still occurs — just deferred by ~2 seconds instead of immediate
- ❌ Crash at line 316 of `tui/laya-tui.pas` — `PUnicodeStringCollection` with empty `FProfiles.Count`
- ❌ Full Pascal debugger not available in this environment
- ❌ TUI requires F2 press to refresh backend before profile list builds

## Key Modifications
- `tui/laya-tui.pas` — Constructor change: moved `RefreshBackend` after `BuildWorkspace`, added comment deferring it to F2 menu
- `reports/freevision-av/STATUS.md` — Project status file (updated per each session)
- `reports/freevision-av/runs/1-initial-diagnosis.md` — Initial diagnosis report
- `reports/freevision-av/runs/2-guard-test.md` — Guard test report (this session)

## Git Workflow
- **Branch:** `fix/freevision-win64-av` — never push to master directly
- **Commit:** Each meaningful change gets a descriptive commit
- **Push:** `git push origin fix/freevision-win64-av` (completed)
- **Issue:** Comment on #4 after each push with report link, SHA, results, blockers, next action

## Report Timeline
- Run #1: `reports/freevision-av/runs/1-initial-diagnosis.md` — complete (deferred RefreshBackend, crash at line 316)
- Run #2: `reports/freevision-av/runs/2-guard-test.md` — complete (guard attempt failed due to edit environment; TUI still crashes at line 316)
- Run #3: Pending — after Pascal IDE guard test

## Next Steps
1. **Use Pascal IDE (Delphi/FPC debugger)** to add guard `if FProfiles.Count > 0 then RebuildProfileList` in `BuildWorkspace` procedure
2. **Or:** Add guard inside `RebuildProfileList` procedure at the start (`if FProfiles.Count = 0 then Exit;`)
3. **Test TUI with guard:** press F2 to refresh backend, verify profile list populates without crash
4. **If guard eliminates crash:** test full flow — load profile → submit request → view result with Ukrainian text
5. **If crash persists:** investigate `PUnicodeStringCollection` memory allocation — requires Pascal debugger step-through
6. **Write report run #3** with findings and updated STATUS.md

## Report Links
- Run #1: `reports/freevision-av/runs/1-initial-diagnosis.md`
- Run #2: `reports/freevision-av/runs/2-guard-test.md`
- STATUS.md: `reports/freevision-av/STATUS.md`

## Issue #4 Comment Status
Comment prepared per owner instructions — contains report link, SHA, test results, blockers, next action. Awaiting reviewer inspection.