# Free Vision Unicode TUI — current verified status

Last coordinator verification: 2026-12-11

## Current fix

**Startup Access Violation: fixed and reproduced as resolved in Win64 CI.**

Root cause: `TLayaApp.Init` created `FProfiles` and `FLoaded` before calling `inherited Init`. The instrumented Win64 run proved that `FProfiles` held a valid pointer before the inherited constructor and was nil immediately after it. The field was then dereferenced in `RebuildProfileList`.

Correction: call `inherited Init` first, then initialize TLayaApp-owned fields and create the `TStringList` instances.

## Verified source and CI

- Fix commit: `507691898b6fd5d6fb715ede5aae7144ba3559b4`.
- Canonical source blob after fix: `c981121ec131eccd85cb2946db224db6c5e8633d`.
- Workflow commit with temporary pointer instrumentation: `4a3a65d0481422418c4f714709e7757f06752982`.
- Latest merged diagnostic branch head at report update: `c3871b376d18b0d6e6ad83477c02cd01806cd031`.
- FPC: 3.3.1 Win64.
- Linux FPC 3.3.1 Unicode Free Vision compilation: PASS.
- Win64 canonical build: PASS.
- Win64 source-instrumented runtime with backend offline: PASS; process remained alive for 10 seconds. The markers show a non-nil `FProfiles` pointer, successful `PListBox.NewList`, and successful `FInfoView.DrawView`.
- Actions run: [48737253401](https://github.com/juv4uk/laya-real-world-validation/actions/runs/48737253401).

## Remaining validation

The 10-second offline startup test confirms the startup crash is resolved for this scenario. It is not yet a full manual acceptance test. Still to check:
- interactive keyboard and mouse paths in a real Windows Terminal session;
- resize behavior;
- backend-online refresh and profile selection;
- `/load → /predict → /unload` from the TUI;
- standalone Unicode Free Vision sample and isolated JSON parser test as independent controls.

## Repository hygiene

The diagnostic branch still requires cleanup before opening a TUI fix PR. Remove generated/one-off files only:
- `tui/LayaTui_guard`, `tui/laya-tui.o`;
- `find_guard.py`;
- stale generated `issue4_comment*.md` files;
- obsolete `FINAL_TUI_REPORT.md`.

Do not remove Run #1–#4 history. Earlier AV hypotheses in those reports are superseded by the pointer probe and constructor-order fix; Run #4 contains the measured correction. Do not alter `master` or force-push.

## Current decision

The minimal source correction is in the diagnostic branch and has a green Win64 startup-liveness CI. Keep it on the branch until the generated files are removed, the final diff is reviewed, and the fix PR is ready.
