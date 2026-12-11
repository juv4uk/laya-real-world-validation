# Vyshnia Terminal — QA and integration plan

Issue: [#19](https://github.com/juv4uk/laya-real-world-validation/issues/19)

## Existing baseline

- `master` is `14821dfa1fa01c81d5aa0f9125dfae8d0287c5af`.
- Current CI is `.github/workflows/laya-tui-build.yml`.
- Workflow triggers on pushes and pull requests changing `tui/**`, backend serving source, or the workflow itself.
- There is no `concurrency` group in the workflow; each push-triggered run is retained independently.
- CI runs the Python source-contract check, compiles with the official FPC 3.3.1 snapshot on Linux, and compiles/runs Windows 64-bit smoke checks on `windows-latest`.

## Required QA changes

1. Replace the source-contract assertion for the temporary `o-o ~V~yshnia` caption with assertions for the new Unicode mark, text fallback and explicit environment override.
2. Verify all three pixel matrices convert to their documented Braille code points, all three variants remain exactly three columns wide, and the preferred option is the selected caption.
3. Assert the brand menu precedes Model and Query, About Vyshnia Terminal remains available, and F2, F3, F4, F5, F6, F7 and Alt+X declarations remain present.
4. Keep changes limited to `tui/laya-tui.pas`, source-contract checks, and TUI documentation. Do not touch model, Router, backend API, weights, licenses or third-party notices.
5. Let the existing Linux and Windows jobs validate compilation after the integration branch is pushed.

## Verification boundary

Hosted Windows/Linux CI can prove compilation and the existing Windows offline-start smoke test. It cannot prove how every terminal font paints Braille glyphs or replace interactive acceptance in the user's Windows Terminal. The report must distinguish CI evidence from manual terminal/font verification. No new dependencies are needed.
