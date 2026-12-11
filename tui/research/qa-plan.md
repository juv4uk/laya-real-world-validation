# Vyshnia Terminal — QA and integration plan

Base: 14821dfa1fa01c81d5aa0f9125dfae8d0287c5af

## Required automated checks

Extend the existing python tui/check_contract.py contract check rather than adding a test dependency. Assert:

1. The brand caption remains the first top-level menu item, before «Модель» and «Запит».
2. The six Braille code points are the intended BMP characters and are produced as a six-cell UnicodeString.
3. The ASCII fallback exists and is selected by --brand-ascii or VYSHNIA_BRAND=ascii.
4. «Про Vyshnia Terminal» and Alt+X remain present.
5. F2, F3, F4, F5, F6, F7 command/key bindings remain unchanged.
6. Ukrainian captions and the existing {$codepage utf8} directive remain intact.
7. No emoji is used for the brand mark.

## Existing build coverage

.github/workflows/laya-tui-build.yml already runs the source-contract script and builds the Free Vision Unicode TUI with FPC 3.3.1 on both ubuntu-latest and windows-latest. It runs on each matching push and pull request. The workflow currently has no concurrency group; do not add one, so independent pushes keep independent workflow runs.

The Win64 job also runs --help and an offline startup hold. Extend the help output to advertise the fallback flag; no backend or model operation is required.

## Limits of source/CI validation

A successful compiler build verifies the API/string integration, not whether a particular Windows Terminal profile's selected fonts contain all Braille Pattern glyphs. GitHub-hosted CI cannot replace a screenshot/interactive check on the target terminal. Keep these separate in the final report.

## Regression scope

Do not edit Router, weights, serving API, inference, or key command IDs. Do not change PMenuBar focus/drawing internals. Keep the menu order and the existing About/Exit entries. Test narrow terminals by inspecting the menu title's six-cell mark plus existing label width; do not shrink or remove menu entries to force a fit.
