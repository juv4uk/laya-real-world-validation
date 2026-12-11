# Vyshnia menu mark — QA and integration plan

Base: `14821dfa1fa01c81d5aa0f9125dfae8d0287c5af`. Canonical coordination issue: #20; related request: #18.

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
| Windows Terminal + Cascadia Mono | Auto-select 4-cell Braille mark; Ukrainian menu remains legible | `WT_SESSION` host detection and CI width test pass; interactive session still required |
| Windows Terminal + custom font lacking Braille | Use `LayaTui.exe --brand-ascii` or `VYSHNIA_BRAND=ascii` | Explicit fallback is compile/runtime width-tested; visual run requires the user's terminal |
| Linux UTF-8 terminal with Braille font and non-`dumb` TERM | Auto-select same four-cell mark | POSIX locale precedence + TERM gate and CI width test pass; actual visual run is not implied |
| Unknown/non-UTF-8 host | Automatically use ASCII `o-o` | Host policy is source-contract-tested; custom-font fallback can be forced with `--brand-ascii` / `VYSHNIA_BRAND=ascii` |
| Narrow terminal | Header still fits; submenu remains keyboard-accessible | `CStrLen` asserts 12-column Braille and 11-column ASCII captions; manual run at 80/100/120 columns remains required |

## CI evidence for code/test commit

Latest code/test commit (host auto-fallback included): `30e3fe8fa7565fbdd54f0feee2abfbd73c8f6c4d`.

| Workflow/job | Result |
|---|---|
| Push: Linux FPC 3.3.1 compile + source contract + host auto-fallback + `--brand-selftest` | PASS |
| Push: Windows Win64 FPC 3.3.1 build + `--help` + host auto-fallback + `--brand-selftest` + 10-second offline startup + artifact upload | PASS |
| Push: validation scaffold self-test | PASS |
| Pull request: Linux FPC 3.3.1 compile + source contract + host auto-fallback + `--brand-selftest` | PASS |
| Pull request: Windows Win64 FPC 3.3.1 build + `--help` + host auto-fallback + `--brand-selftest` + 10-second offline startup + artifact upload | PASS |
| Pull request: validation scaffold self-test | PASS |

Runtime brand-width self-test output on both Linux and Windows:
`PASS: Braille mark is 4 terminal cells; ASCII fallback is 3 cells.`

Push-triggered runs:
- TUI build: https://github.com/juv4uk/laya-real-world-validation/actions/runs/48762345545
- Validation scaffold self-test: https://github.com/juv4uk/laya-real-world-validation/actions/runs/48762345301

Pull-request runs:
- TUI build: https://github.com/juv4uk/laya-real-world-validation/actions/runs/48762353145
- Validation scaffold self-test: https://github.com/juv4uk/laya-real-world-validation/actions/runs/48762352996

An intermediate run caught a stale source-contract assertion after the shared caption helper was extracted; it was corrected before the latest code/test commit. The final push and PR runs above pass with the automatic host fallback enabled. No prior workflow run was canceled or replaced.

## Manual acceptance before closing the issue

- Launch under user's Windows Terminal and inspect normal/highlighted states for the brand item.
- Open About and Exit from first menu.
- Use F2–F7 and Alt+X.
- Repeat with `--brand-ascii`.
- Build and launch with Linux FPC 3.3.1 in a UTF-8 terminal.
- Confirm Ukrainian labels before and after opening menus.

CI build success is not proof of interactive font rendering, terminal layout, or keyboard UX; report these separately.
