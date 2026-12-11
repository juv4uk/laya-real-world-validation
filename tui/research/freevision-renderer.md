# Vyshnia Terminal — Free Vision renderer study

Base: 14821dfa1fa01c81d5aa0f9125dfae8d0287c5af

## Existing menu path

The top row is constructed in TLayaApp.InitMenuBar in tui/laya-tui.pas:

- NewSubMenu builds the leftmost brand entry.
- NewMenu retains the child commands, including «Про Vyshnia Terminal» and Alt+X.
- The next top-level entries are «Модель» and «Запит».
- The source is compiled against the Unicode Free Vision units (UMenus, UViews, UDrivers, UApp) with FPC 3.3.1.

## Rendering options

| Method | Menu-bar fit | Unicode/font dependency | Assessment |
|---|---|---|---|
| ASCII o-o | One row, 3 cells | None | Strong fallback, not a sufficiently distinctive primary mark |
| Braille Patterns | One row, 6 cells; 2×4 dots per cell | Unicode glyph/font coverage | Best compact one-bit design; no new library or custom view |
| Block/quadrant glyphs | One row possible, but low vertical detail; two rows preferred | Unicode glyph/font coverage and block metrics | Less legible than Braille in a single menu row |
| Owner-drawn/custom menu view | Depends on custom draw implementation | Terminal driver and view internals | Unnecessary risk to menu focus, hotkeys, and clipping |

## Chosen implementation contract

Use a normal Unicode menu title returned as UnicodeString: six BMP code points from U+2800–U+28FF followed by a space and the existing hotkey-marked Vyshnia caption. Each Braille code point maps to one Unicode cell, so the ordinary PMenuBar layout and hotkey parsing remain in charge.

Do not implement a PMenuBar subclass or alter drawing/focus code. Do not insert combining characters or emoji. Keep {$codepage utf8} and all existing Ukrainian captions untouched.

## Fallback

There is no portable menu API in the current application that can reliably query the selected terminal font's glyph coverage before drawing. Do not infer support from TERM or WT_SESSION; these identify terminal environments, not installed glyphs. Instead support a deterministic user override:

- LayaTui.exe --brand-ascii
- VYSHNIA_BRAND=ascii

Both render the existing o-o Vyshnia marker. This is a documented fallback, not automatic glyph detection.

## Compatibility boundary

The Unicode Free Vision documentation describes Unicode screen cells and Linux/Windows testing; the application already relies on the Unicode units and Ukrainian captions. That supports using BMP Unicode characters at the string/API boundary. It does not prove every installed terminal font renders Braille correctly. Windows Terminal glyph coverage and final visual balance must be verified in a real interactive session.
