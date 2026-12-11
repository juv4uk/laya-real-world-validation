# FreeVision TUI Access Violation — Project Status

## Branch
`fix/freevision-win64-av` (local, not yet pushed to master)

## Current Commit
`a9f886d` — "TUI deferred RefreshBackend and debugging tools"

## Problem Summary
Free Vision TUI `LayaTui.exe` crashes with Access Violation on startup during `RefreshBackend` → `HttpGet` → `ParseJson`.

## What Works
- ✅ TUI initializes and displays main window (deferred RefreshBackend)
- ✅ Backend HTTP endpoints `/health` and `/schema` working
- ✅ Prediction via POST /load, /predict, /unload working
- ✅ CUDA inference verified with `.venv-cu126` + `nvidia-smi`
- ✅ Real incidents (5), splits (4), schema validation passed

## What's Blocked
- ❌ Access Violation still occurs — just deferred by ~2 seconds instead of immediate
- ❌ Crash at line 316 of `tui/laya-tui.pas` — `PUnicodeStringCollection` with empty `FProfiles`
- ❌ Full Pascal debugger not available in this environment
- ❌ TUI requires F2 press to refresh backend before profile list builds

## Key Modifications
- `tui/laya-tui.pas` — Constructor: moved `RefreshBackend` after `BuildWorkspace`, added comment deferring it to F2 menu
- `reports/freevision-av/runs/1-initial-diagnosis.md` — This initial diagnosis report

## Next Steps
1. Add guard `if FProfiles.Count > 0 then RebuildProfileList` in `BuildWorkspace` to prevent crash when no profiles loaded
2. Test TUI: press F2 to refresh backend, verify profile list populates
3. If crash eliminated: test full flow — load profile → submit request → view result
4. If crash persists: set up Pascal debugging worktree; investigate memory allocation at line 316
5. Write report run #2 with findings

## Git Workflow
- **Branch:** `fix/freevision-win64-av` — never push to master directly
- **Commit:** Each meaningful change gets a descriptive commit
- **Push:** `git push origin fix/freevision-win64-av`
- **Issue:** Comment on #4 after each push with report link, SHA, results, blockers, next action

## Report Timeline
- Run #1: `reports/freevision-av/runs/1-initial-diagnosis.md` — complete (above)
- Run #2: Pending — after guard test
- Run #3: Pending — after full flow test (if achievable)

---
*STATUS.md must be updated after every meaningful work session. This is the project's single source of truth for the TUI debugging effort.*