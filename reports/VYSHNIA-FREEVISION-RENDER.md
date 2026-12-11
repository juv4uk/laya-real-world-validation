# Vyshnia Terminal — Free Pascal / Free Vision Engineer report

Base: `14821dfa1fa01c81d5aa0f9125dfae8d0287c5af`

## Findings from the current source

- The application imports the Unicode units `UDrivers, UViews, UMenus, UDialogs, UApp`.
- In the Unicode variant of Free Vision `UMenus`, `TMenuStr = UnicodeString`; `NewSubMenu` accepts a `TMenuStr`.
- `TMenuBar.Draw` is already implemented by Free Vision and renders each `PMenuItem.Name` through `MoveCStr`.
- Menu item geometry is calculated by `CStrLen` and `CTextWidth`. In the Unicode driver implementation, `CStrLen` iterates extended grapheme clusters and calls `ExtendedGraphemeClusterDisplayWidth`; the Unicode display-width implementation treats the Braille raster cells used here as single-column characters.
- `PMenuBar` is a one-row view. An owner-drawn replacement cannot display a multi-row bitmap without changing layout and menu navigation. It is unnecessary for this mark.

## Rendering options

| Method | Advantages | Risks | Decision |
|---|---|---|---|
| UTF-8 Braille Patterns U+2800–U+28FF | 2×4 monochrome pixels per terminal cell; 3 cells form a 6×4 mark; `UnicodeString` is supported | Custom fonts may lack Braille glyphs | Primary mark, with explicit override |
| Geometric Unicode circles/diagonals | Visually familiar | Font metrics and diagonal/shape design vary; leaf remains ambiguous | Rejected |
| ASCII `o-o` | Very high compatibility | Not a recognizable cherry logo | Fallback only |
| Owner-drawn `PMenuBar` | Full control over drawing | Would replace standard drawing path and still has only one row; adds navigation/regression risk | Rejected |

Windows Terminal documents Cascadia Mono as its default profile font. Published glyph coverage for Cascadia Mono includes the complete Braille Patterns block, but Windows Terminal profiles can select other fonts; therefore the executable cannot promise every profile has those glyphs. No stable terminal API exposes the active font's glyph coverage to this TUI.

## Integration contract

Use the standard menu item with a Unicode string label:

- Default label prefix: `⣰⠛⣆ ` (U+28F0 U+281B U+28C6).
- Fallback prefix: `o-o `.
- Set `VYSHNIA_BRAND_MARK=ascii` before launching to force the fallback. Any other value, including an unset variable, selects the Braille mark.
- Preserve the `~V~yshnia` accelerator text after the mark. The Braille prefix itself contains no tilde controls.
- Do not change menu item ordering, menu commands, status-line bindings or key codes.

This uses the existing Unicode Free Vision API and does not require a custom font, package or dependency. It also leaves the Ukrainian menu strings on the same Unicode path as before.
