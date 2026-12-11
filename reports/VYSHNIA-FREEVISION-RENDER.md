# Vyshnia Terminal — Free Pascal / Free Vision Engineer report

Base: `14821dfa1fa01c81d5aa0f9125dfae8d0287c5af`

## Findings from the current source

- The TUI imports `UDrivers, UViews, UMenus, UDialogs, UApp`; the source declares `{$codepage utf8}`.
- In Unicode Free Vision, `UMenus` declares `TMenuStr = UnicodeString`; `NewSubMenu` accepts that string type.
- The standard `TMenuBar.Draw` writes the label using `MoveCStr`. Menu width is calculated via `CStrLen` and text-display-width functions.
- The Unicode driver implementation of `CStrLen` iterates extended grapheme clusters and uses `ExtendedGraphemeClusterDisplayWidth`.
- `PMenuBar` is a one-row menu. A multiline, owner-drawn logo would require a layout redesign and risks separating drawn text from menu hit-testing/focus. It is unnecessary.

## Rendering options

| Method | Advantages | Risks | Decision |
|---|---|---|---|
| Braille Patterns U+2800–U+28FF | Each cell is a monochrome 2×4 raster; four cells encode the final 8×4 logo; no image or dependency | Needs a font with Braille glyph coverage | Primary |
| Geometric Unicode circles/diagonals | Two fruits can be suggested compactly | Leaf is ambiguous; glyph metrics and outlines vary | Rejected |
| ASCII `o-o` | Reliable width and broad compatibility | Does not communicate the full cherry + leaf brand | Explicit fallback |
| Owner-drawn `PMenuBar` | Total visual control | Reimplements standard draw behavior without gaining a second menu row | Rejected |
| Emoji | Familiar fruit symbol | Color, emoji presentation, font fallback and variable width | Rejected |

## Final rendering contract

- Primary label: `⢠⣔⢫⣄ ~V~yshnia`.
- The four Braille cells encode this canonical 8×4 raster:

  ```text
  ....##..
  ...##...
  .##..##.
  .###.###
  ```

- ASCII fallback: `o-o ~V~yshnia`.
- Force ASCII with `--brand-ascii` or `VYSHNIA_BRAND=ascii`.
- Force the Braille logo with `--brand-braille`.

This remains ordinary Unicode menu text passed to the existing `PMenuBar`; no custom drawing component or third-party dependency is needed. The original mnemonic `~V~` remains attached to Vyshnia.

## Compatibility

Microsoft documents Cascadia Mono as the default Windows Terminal font. Available glyph-coverage evidence lists the full Braille Patterns range for Cascadia Mono. Windows Terminal profiles can use other fonts, and Linux font choice is user-controlled; no dependable Free Vision API reports glyph coverage of the active terminal font. Therefore the fallback is explicit rather than guessed.

## Protected behavior

The brand menu is still first. The About item, Model and Query menus, existing shortcuts and menu navigation remain in the existing PMenuBar structure. Backend, model weights, Router, inference, dependency set, licenses and third-party notices are outside this change.
