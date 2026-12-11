# Free Vision Unicode menu rendering — findings

Base: `14821dfa1fa01c81d5aa0f9125dfae8d0287c5af`.

## Existing implementation

`tui/laya-tui.pas` compiles with `{$codepage utf8}` and imports `UDrivers, UViews, UMenus, UDialogs, UApp`. The first menu header is created through `NewSubMenu(...)` and passed to `PMenuBar.Init`; the brand is already a standard menu item, not a custom-drawn control.

The FPC Unicode Free Vision port uses `UnicodeString` and Unicode character cells in its enhanced video buffer. Its documented capabilities include combining sequences, East Asian wide characters, and fallbacks to legacy KVM drivers on platforms without Unicode support. Unicode-enabled unit names carry the `U` prefix; mixing legacy and Unicode unit families is unsupported.

## Rendering options

| Method | Pros | Risks / decision |
|---|---|---|
| Plain ASCII (`o-o`) | Near-universal; stable width | Not a distinctive cherry pixel mark; keep as fallback |
| Braille Patterns (2×4 dots per one-cell glyph) | Four Unicode cells encode an 8×4 1-bit raster; no image or dependency; glyphs are single-column | Requires a font with Braille block coverage; select as primary on standard Windows Terminal/Cascadia Mono |
| Block/quadrant characters | Crisp solid pixels | Lower useful resolution per one-row menu item; some shapes vary by font and often need more cells |
| Emoji / color emoji | Often recognizable | Color, presentation selectors, variable width, font fallback and emoji width differences; rejected |
| Custom `PMenuBar` owner drawing | Full control | Unnecessary API override, can diverge from menu hit-testing, focus and keyboard navigation; rejected |

## Compatibility evidence

- FPC Free Vision documentation: https://wiki.freepascal.org/Free_Vision
- FPC trunk Unicode unit naming/notes: https://wiki.freepascal.org/FPC_New_Features_Trunk
- Microsoft: Windows Terminal ships with Cascadia Code and Cascadia Mono and uses Cascadia Mono by default: https://learn.microsoft.com/en-us/windows/terminal/cascadia-code
- Glyph coverage reference for Cascadia Mono shows all 256 Braille Pattern code points: https://beniza.github.io/glyph-sleuth/font/cascadia-mono/

This supports Braille as the default for Windows Terminal's default font, but does not prove every user's chosen font has these glyphs.

## Chosen implementation

Use ordinary Unicode menu text: `⢠⣔⢫⣄ Vyshnia`. No custom drawing or menu class override. Existing `~V~` mnemonic remains attached to Vyshnia; the submenu and all child items remain unchanged.

Default host selection:
- Windows Terminal (`WT_SESSION` is present): use the Braille mark.
- Linux: use Braille only when the effective locale (`LC_ALL`, else `LC_CTYPE`, else `LANG`) is UTF-8 and `TERM` is neither empty nor `dumb`.
- Other/unknown hosts: use ASCII `o-o` automatically.

Explicit overrides:
- `--brand-ascii` or `VYSHNIA_BRAND=ascii` forces text fallback.
- `--brand-braille` or `VYSHNIA_BRAND=braille` forces the pixel mark.

A terminal application cannot reliably query whether the selected font contains a particular glyph: terminal/font fallback behavior is outside the Free Vision menu API. Host detection therefore covers known UTF-8 environments only; a custom font without Braille glyphs must use the explicit ASCII override.

## Scope

Only the menu header changes. No new dependencies, no changes to backend, Router, model weights, inference, key commands, or third-party licenses.
