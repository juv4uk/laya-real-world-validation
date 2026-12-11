# Vyshnia Terminal — QA / Integration Engineer report

Base: `14821dfa1fa01c81d5aa0f9125dfae8d0287c5af`

## Baseline invariants

The menu bar is currently composed in `TLayaApp.InitMenuBar`. The brand submenu is the first menu item, followed by `Модель` and `Запит`. “Про Vyshnia Terminal” is the first brand submenu command. The existing keyboard map is F2 refresh, F3 query, F4 model selection, F5 load, F6 unload, F7 copy and Alt+X exit.

The current CI workflow already has independent Linux and Windows x86-64 jobs and compiles with FPC 3.3.1. Linux runs `tui/check_contract.py`; Windows compiles and smoke-tests the executable. Neither job currently verifies the brand mark's pixel data.

## QA plan for integration

1. Add source-contract assertions for the brand-menu position, About item, Model/Query menu ordering, and unchanged F2–F7 / Alt+X command bindings.
2. Decode the three Braille code points in a Python standard-library test and compare the resulting 6×4 raster with the canonical pixel matrix.
3. Verify the menu label has a deterministic ASCII fallback and that fallback selection is an explicit environment variable, not terminal-encoding autodetection.
4. Keep all changes inside the TUI source, TUI documentation, source-contract tests and TUI build workflow. Do not edit backend, model, weights, Router or inference.
5. Run the source-contract checks and FPC 3.3.1 compilation in both Windows and Linux CI. CI compile/smoke results do not prove the exact glyph appearance in a user's custom terminal font; interactive visual confirmation remains a separate acceptance item.

## Width and input safety

The selected mark is three single-column Braille cells. This is less intrusive than geometric multi-character art and does not alter any menu command or accelerator. The menu keeps its standard Free Vision draw path, so selection colours, focus changes and keyboard navigation remain owned by `PMenuBar`.

The fallback is exactly three ASCII columns, preserving the same menu width. Existing Ukrainian labels are not rewritten or re-encoded. No changes to existing licence files or third-party notices are needed.
