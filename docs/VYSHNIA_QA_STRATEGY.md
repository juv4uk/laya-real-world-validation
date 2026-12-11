# Vyshnia menu mark — QA and integration plan

Base: `14821dfa1fa01c81d5aa0f9125dfae8d0287c5af`. Related tracking issue: #18.

## Protected behavior

- Brand menu is first, before «Модель» and «Запит».
- «Про Vyshnia Terminal» and Alt+X exit item remain.
- F2 refresh, F3 prompt, F4 select, F5 load, F6 unload, F7 copy, Alt+X quit retain their existing command IDs and key codes.
- Pascal source remains UTF-8 and uses the Unicode Free Vision unit family.
- No model/backend/inference source is edited.

## Automated checks to add/update

1. Recompute the 8×4 raster as four Unicode Braille Pattern code points and assert it equals the Pascal constant.
2. Assert the ASCII fallback and both CLI/environment selectors are present.
3. Assert the menu uses the brand label first and preserves ordering of «Модель» and «Запит».
4. Assert About item and all keyboard constants remain present.
5. Assert no emoji presentation character is used for the brand.

Existing CI workflow `.github/workflows/laya-tui-build.yml` already includes Linux FPC 3.3.1 compile and Windows Win64 FPC 3.3.1 build/smoke test. It uses path filters for `tui/**`, and has no `concurrency` cancellation group. A change to TUI sources will therefore trigger the existing per-push workflow. No workflow-level concurrency key should be introduced.

## Runtime validation matrix

| Environment | Expected validation | Evidence status |
|---|---|---|
| Windows Terminal + Cascadia Mono | Braille mark 4 cells wide; Ukrainian menu remains legible | Source/font compatibility evidence; interactive session still required |
| Windows Terminal + custom font lacking Braille | Run `LayaTui.exe --brand-ascii` or set `VYSHNIA_BRAND=ascii` | Fallback path can be compile/contract-tested; visual run requires the user's terminal |
| Linux UTF-8 terminal with Braille font | Same four-cell mark | Linux CI compiles only; actual visual run is not implied |
| Narrow terminal | Header still fits; submenu remains keyboard-accessible | Check static label width and manual run at 80/100/120 columns |

## Manual acceptance before closing the issue

- Launch under user's Windows Terminal and inspect normal/highlighted states for the brand item.
- Open About and Exit from first menu.
- Use F2–F7 and Alt+X.
- Repeat with `--brand-ascii`.
- Build and launch with Linux FPC 3.3.1 in a UTF-8 terminal.
- Confirm Ukrainian labels before and after opening menus.

CI build success is not proof of interactive font rendering, terminal layout, or keyboard UX; report these separately.
