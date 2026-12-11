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
- Latest full TUI pipeline for the unchanged TUI source/workflow: [run 48738323667](https://github.com/juv4uk/laya-real-world-validation/actions/runs/48738323667) — Linux and Win64 jobs passed, including the 10-second canonical offline-startup check.
- Fixture self-test on that same code revision: [run 48738323480](https://github.com/juv4uk/laya-real-world-validation/actions/runs/48738323480) — PASS.
- Later branch self-test after documentation cleanup: [run 48740727718](https://github.com/juv4uk/laya-real-world-validation/actions/runs/48740727718) — PASS.
- Original pointer-probe evidence: [run 48737253401](https://github.com/juv4uk/laya-real-world-validation/actions/runs/48737253401).

## Remaining validation

The 10-second offline startup test confirms the startup crash is resolved for this scenario. It is not a full interactive or online acceptance test. Still to check:
- keyboard and mouse paths in a real Windows Terminal session;
- resize behavior;
- backend-online refresh and profile selection;
- `/load → /predict → /unload` from the TUI;
- standalone Unicode Free Vision sample and isolated JSON parser test as independent controls.

## Repository hygiene and PR dependency

- Draft PR #15 is based on `chore/repo-artifacts-provenance-cleanup`, the head branch of draft PR #14.
- The current PR #15 diff contains eight files: the TUI source, its CI workflow, this status file, and Run #1–#5 investigation reports. It does not reintroduce generated TUI executables, object/unit files, or temporary local diagnostic scripts removed by PR #14.
- The stale generated `issue4_comment_final.md` was removed; it repeated superseded claims that the TUI still crashed and that historical incident records were verified.
- Run #1–#3 are retained as historical diagnostics only. Their empty-list/guard hypotheses are superseded by the pointer probe. Run #4's coordinator addendum and the corrected Run #5 summary document the established cause and current test scope.
- The current repository provenance audit classifies the old LW and FX incident examples as `unverified`. They are not evidence-backed real incidents or a real-world evaluation set.
- PR #14 must be reviewed and merged before PR #15. Neither PR is merged.

## Current decision

The minimal constructor-order correction is in draft PR #15 and passed the hosted Win64 offline-startup check, Linux compile, and fixture self-test. Keep both PRs in draft until their diffs and provenance notes are reviewed. After PR #14 is merged, review PR #15 again and complete the remaining interactive/backend-online validation before claiming full TUI acceptance.
