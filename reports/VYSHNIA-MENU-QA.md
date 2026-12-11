# Vyshnia Terminal — QA / Integration Engineer report

Base: `14821dfa1fa01c81d5aa0f9125dfae8d0287c5af`; canonical tracking issue: #20; implementation PR: #25.

## Protected behavior

- Brand menu remains first, before «Модель» and «Запит».
- «Про Vyshnia Terminal» and the exit menu item remain reachable.
- F2 refresh, F3 prompt, F4 model selection, F5 load, F6 unload, F7 copy, Alt+X exit are unchanged.
- Pascal source remains UTF-8 and uses Unicode Free Vision.
- No model, weight, Router, backend API, inference, license or third-party code is edited.

## Automated checks

The integrated `tui/check_contract.py` recomputes the approved 8×4 raster using the Unicode Braille dot mapping, verifies the four encoded cells, checks the ASCII fallback and the `--brand-ascii` / `--brand-braille` flags plus `VYSHNIA_BRAND`, checks menu ordering and preserved key identifiers.

The existing TUI workflow has no cancellation `concurrency` group. Every push has an independent run.

## CI evidence for PR head

PR head: `3e641f3c5a6449827bfdfb67b8b6c8b78880a287`.

| Workflow/job | Result |
|---|---|
| Free Vision TUI build — Linux FPC 3.3.1 | PASS |
| Free Vision TUI build — Windows Win64 FPC 3.3.1 | PASS |
| Windows --help smoke test | PASS |
| Windows offline console startup hold | PASS |
| Validation scaffold self-test | PASS |

PR workflow run: https://github.com/juv4uk/laya-real-world-validation/actions/runs/48759867056
Self-test run: https://github.com/juv4uk/laya-real-world-validation/actions/runs/48759867325
Push-triggered build run for code commit: https://github.com/juv4uk/laya-real-world-validation/actions/runs/48759568045

## Runtime caveat / manual acceptance

Hosted builds and the Windows offline startup hold prove compile/startup, not the appearance of the glyph in every custom font or the interactive menu in the owner's terminal. Windows Terminal with Cascadia Mono has source-supported Braille coverage; custom Windows Terminal fonts and Linux terminals still require manual visual inspection. Force the fallback with `--brand-ascii` or `VYSHNIA_BRAND=ascii`.

Verify About, focus/highlight state, all old keys, Ukrainian labels and a narrow terminal manually before closing the tracking issue. No claim of interactive local-terminal visual validation is made here.
