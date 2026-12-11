# Vyshnia Terminal — Free Vision rendering investigation

Issue: [#19](https://github.com/juv4uk/laya-real-world-validation/issues/19)

## Findings in the current application

- `tui/laya-tui.pas` already compiles as UTF-8 (`{$codepage utf8}`) and uses only Unicode Free Vision units: `UDrivers, UViews, UMenus, UDialogs, UApp`.
- The leftmost item is constructed as a `NewSubMenu(...)` caption inside `TLayaApp.InitMenuBar`; the brand label is a Unicode string, not a custom drawn widget.
- The title row is one terminal row high. A multiline logo would require a custom menu-bar/layout component and is not justified for a compact mark.

## Rendering options

| Method | Advantages | Risks | Decision |
|---|---|---|---|
| BMP Braille Patterns (three cells, 6×4 dots) | monochrome, one-column cells, four vertical dot rows, no external dependency; uses Unicode Free Vision already in the app | depends on glyph coverage in terminal font; dot art is intentionally tiny | **Use in a known UTF-8 terminal** |
| Block/box drawing symbols | easy to read as a line icon | East Asian ambiguous-width/font fallback can change alignment; not a real pixel grid | Do not use as primary mark |
| Emoji cherry | instantly recognizable | often rendered in color and/or double-width; presentation selector is not reliable across terminal fonts | Reject |
| ASCII `o^o` | portable, fixed 3 columns, preserves menu layout | lower brand fidelity | Fallback |

Free Vision's Unicode version uses enhanced video cells and UnicodeString-based text. The FPC Free Vision documentation records support for Windows and Linux, non-BMP text, East Asian wide characters and combining characters; Unicode units use a `U` prefix. The project already uses the required Unicode units and FPC 3.3.1 in CI.

References:
- [Free Vision — Unicode version](https://wiki.freepascal.org/Free_Vision#Unicode_version)
- [FPC Unicode support](https://wiki.freepascal.org/FPC_Unicode_support)
- [FPC Console Mode Pascal — UTF-8 output on Windows](https://wiki.freepascal.org/Console_Mode_Pascal#Unicode_(UTF8)_output)

## Runtime policy

Use the 3-cell Braille mark only when the host is a known UTF-8 terminal:
- Windows: `WT_SESSION` is present (Windows Terminal).
- Linux: `LC_ALL`, `LC_CTYPE`, or `LANG` specifies UTF-8, and `TERM` is not empty or `dumb`.

Provide `VYSHNIA_MARK=ascii` to force the fallback and `VYSHNIA_MARK=unicode` to force the Braille mark when a user knows their terminal font supports it. Default is automatic detection.

Important limitation: terminals do not provide a portable query for the active font's glyph coverage. Automatic detection can verify the UTF-8 host/locale, not whether a user-selected font contains every Braille glyph. The explicit ASCII override is therefore required and documented. This avoids emoji and keeps both variants exactly three columns wide.
