# Run #5 — corrected investigation summary

Date: 2026-12-11

> **Coordinator correction:** This report replaces the earlier intermediate Run #5 summary. That draft repeated the pre-fix hypothesis that the TUI still crashed in `RebuildProfileList`, and it incorrectly described unverified incident records and unfinished splits as real-world evidence. Those statements are superseded by the pointer probe, the constructor-order correction, and the provenance audit. This file is now the concise, current Run #5 summary; use `STATUS.md` as the status index.

## Confirmed root cause

The original `TLayaApp.Init` allocated `FProfiles` and `FLoaded` before calling `inherited Init`.

The hosted Win64 pointer trace showed:

```
AVTRACE after FProfiles.Create ptr=21505760
AVTRACE before inherited Init ptr=21505760
AVTRACE after inherited Init ptr=0
AVTRACE RebuildProfileList FProfiles ptr=0 FProfileList ptr=21506240
AVTRACE immediately before FProfiles.Count
EAccessViolation — exit code 217
```

The inherited constructor cleared the derived object's fields after their allocation. The subsequent `FProfiles.Count` dereference caused the startup Access Violation. The empty `PUnicodeStringCollection` hypothesis and the empty-list guard were not the root cause.

## Source correction

Commit `507691898b6fd5d6fb715ede5aae7144ba3559b4` moved `inherited Init` to the first line of `TLayaApp.Init`. All fields owned by `TLayaApp`, including the two `TStringList` instances, are now initialized after the inherited constructor returns.

The defensive guard `if FProfiles.Count = 0 then Exit;` remains in `RebuildProfileList`, but it is not the fix for the Access Violation. The current constructor still builds the workspace and then calls `RefreshBackend`; the earlier intermediate state with deferred refresh is not the current source behavior.

## Verification evidence

- FPC 3.3.1 Linux Unicode Free Vision compilation: PASS.
- FPC 3.3.1 Win64 canonical build and `--help`: PASS.
- Canonical Win64 TUI with its backend deliberately offline remained alive for 10 seconds; the runner then stopped it intentionally: PASS.
- The source-instrumented diagnostic showed `FProfiles` non-nil at `RebuildProfileList`, and both `PListBox.NewList` and `FInfoView.DrawView` returned: PASS.
- Latest full TUI pipeline on the fix branch before documentation-only corrections: [run 48738323667](https://github.com/juv4uk/laya-real-world-validation/actions/runs/48738323667) — Linux and Win64 jobs passed, including the canonical offline-startup hold.
- Fixture infrastructure self-test on that branch: [run 48738323480](https://github.com/juv4uk/laya-real-world-validation/actions/runs/48738323480) — PASS.
- A later self-test after the branch documentation cleanup: [run 48740727718](https://github.com/juv4uk/laya-real-world-validation/actions/runs/48740727718) — PASS.
- Original pointer-probe evidence: [run 48737253401](https://github.com/juv4uk/laya-real-world-validation/actions/runs/48737253401).

## Claims from the intermediate draft that must not be used as current findings

1. **“The TUI still crashes at line 313.”** Superseded. The pointer probe identified the constructor-order defect, and the post-fix offline Win64 process remained alive for the test interval.
2. **“The TUI was interactive; F2/F3/F5/F6 worked.”** Not established by these hosted startup checks. Keyboard, mouse, and resize behavior remain unverified.
3. **“Five real incidents passed validation and locked splits exist.”** Not supported. The repository provenance audit classifies the historical LW and FX examples as `unverified`; the README states that there are currently no independently verified real incidents and no real-world split files committed. Fixture tests are infrastructure tests, not evidence of model quality.
4. **Backend and CUDA statements in the intermediate table.** They are not evidence for TUI end-to-end acceptance and are not re-asserted by this report.

## Remaining validation

The hosted test proves only the tested startup/liveness scenario with the backend offline. Still outstanding:

- real Windows Terminal keyboard and mouse interaction;
- terminal resize behavior;
- backend-online refresh and profile selection;
- the complete `/load → /predict → /unload` flow through the TUI;
- standalone Unicode Free Vision and isolated JSON parser control tests.

Do not describe these as passed until evidence is captured.

## PR and repository state

- Cleanup PR #14 was merged into `master` as commit `fa4694c2b98b349d0caaac6a0ee4061a73aa007b`.
- TUI fix PR #15 was then merged into `master` as commit `d83a5fbfb040b18c5edf5bd523e9fe06004e5b1b`.
- The exact-PR-head Linux/Win64 workflow passed: [run 48741746105](https://github.com/juv4uk/laya-real-world-validation/actions/runs/48741746105). The fixture infrastructure self-test passed: [run 48741745869](https://github.com/juv4uk/laya-real-world-validation/actions/runs/48741745869).
- Both PRs are closed and merged. The merged TUI fix follows the cleanup commit and does not restore removed build artifacts.
- This report supersedes inaccurate current-state statements in earlier intermediate notes. Run #1–#3 remain historical diagnostics; the Run #4 addendum and this Run #5 correction contain the established root cause and current verification scope.
- Interactive keyboard/mouse/resize and backend-online `/load → /predict → /unload` validation remain open; do not describe TUI acceptance as complete until they pass.
