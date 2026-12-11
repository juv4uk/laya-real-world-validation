# Free Vision Unicode TUI — current verified status

Last coordinator verification: 2026-12-11

## Current fix

**Startup Access Violation: fixed for the tested Win64 offline-startup path.**

Root cause: `TLayaApp.Init` created `FProfiles` and `FLoaded` before calling `inherited Init`. The instrumented Win64 run proved that `FProfiles` held a valid pointer before the inherited constructor and was nil immediately after it. The field was then dereferenced in `RebuildProfileList`.

Correction: call `inherited Init` first, then initialize TLayaApp-owned fields and create the `TStringList` instances.

## Verified source and CI

- Fix commit: `507691898b6fd5d6fb715ede5aae7144ba3559b4`.
- Canonical source blob after fix: `c981121ec131eccd85cb2946db224db6c5e8633d`.
- Workflow commit with temporary pointer instrumentation: `4a3a65d0481422418c4f714709e7757f06752982`.
- FPC: 3.3.1 Win64.
- Linux FPC 3.3.1 Unicode Free Vision compilation: PASS.
- Win64 canonical build and `--help`: PASS.
- Canonical Win64 TUI with backend intentionally offline remained alive for 10 seconds; process was then stopped intentionally: PASS.
- Source-instrumented Win64 diagnostic showed a non-nil `FProfiles`, successful `PListBox.NewList`, and successful `FInfoView.DrawView`: PASS.
- Pre-merge exact-PR-head full TUI pipeline: [run 48741746105](https://github.com/juv4uk/laya-real-world-validation/actions/runs/48741746105) — Linux and Win64 jobs passed, including the 10-second canonical offline-startup check.
- Pre-merge exact-PR-head fixture self-test: [run 48741745869](https://github.com/juv4uk/laya-real-world-validation/actions/runs/48741745869) — PASS.
- Original pointer-probe evidence: [run 48737253401](https://github.com/juv4uk/laya-real-world-validation/actions/runs/48737253401).

## Remaining validation

The 10-second offline startup test confirms the startup crash is resolved for this scenario. It is not a full interactive or online acceptance test. Still to check:
- keyboard and mouse paths in a real Windows Terminal session;
- resize behavior;
- backend-online refresh and profile selection;
- `/load → /predict → /unload` from the TUI;
- standalone Unicode Free Vision sample and isolated JSON parser test as independent controls.

## Repository hygiene and merge state

- Cleanup PR #14 was merged into `master` as commit `fa4694c2b98b349d0caaac6a0ee4061a73aa007b`.
- TUI fix PR #15 was merged into `master` as commit `d83a5fbfb040b18c5edf5bd523e9fe06004e5b1b`.
- Both PRs are closed and merged. The TUI fix landed after the cleanup base and targets the same `master` history.
- The merged PR #15 diff contains eight reviewed files and does not reintroduce generated TUI executables, object/unit files, temporary local diagnostic scripts, the stale `FINAL_REPORT.md`, or `issue4_comment_final.md`.
- Run #1–#3 are retained as historical diagnostics only. Their empty-list/guard hypotheses are superseded by the pointer probe. Run #4's coordinator addendum and the corrected Run #5 summary document the established cause and current test scope.
- The repository provenance audit classifies the old LW and FX incident examples as `unverified`. They are not evidence-backed real incidents or a real-world evaluation set.

## Current decision

The constructor-order correction and repository cleanup are merged into `master`. Hosted Win64 offline startup, Linux compilation, and fixture self-test have passed on the final PR head. The interactive/backend-online validation items above remain separate follow-up work and must be completed before claiming full TUI acceptance.
