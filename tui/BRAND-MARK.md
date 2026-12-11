# Vyshnia Terminal — 1-bit brand mark

## Three compact sketches

The Free Vision menu bar is one text row high, so each proposal is an 8×4 bitmap packed into four Unicode Braille Pattern cells. In the grids below, `#` is a foreground dot and `.` is the menu background.

### A — split stems (selected)

```text
....##..
...##...
..#..#..
.##..##.
```

Braille: `⢀⡔⢫⡀`  
Code points: `U+2880 U+2854 U+28AB U+2840`

The two lower lobes read as separate cherries; a narrow forked stem joins them to one upper leaf.

### B — round crowns

```text
....#...
...###..
..##.##.
.##..##.
```

Braille: `⢀⡴⢳⡄`  
Code points: `U+2880 U+2874 U+28B3 U+2844`

A fuller upper contour, but its one-dot leaf is less distinct at small scale.

### C — leaf canopy

```text
...##...
..####..
.##..##.
.##..##.
```

Braille: `⢠⡞⢳⡄`  
Code points: `U+28A0 U+285E U+28B3 U+2844`

The broad top is clear, although it can read as a canopy rather than a leaf.

## Rendering comparison

| Method | Advantages | Risks | Decision |
|---|---|---|---|
| Braille Pattern Unicode in the native menu label | 2×4 dot matrix per terminal cell; four cells form an 8×4 mark in the existing one-row menu; Free Vision Unicode already stores grapheme clusters in enhanced video cells and calculates their display width | A terminal font may omit the glyphs; user may prefer ASCII | **Selected**, with explicit ASCII fallback |
| Block elements / half blocks | Larger contiguous-looking shapes | Background/foreground handling and font fallback vary; two-tone half-block semantics complicate a strict monochrome mark | Not selected |
| Override `TMenuBar.Draw` and paint a custom buffer | Full control over placement | Duplicates upstream menu rendering, selection attributes, hit rectangles and width logic; increases maintenance risk | Rejected |

## Why the native label is sufficient

The Unicode Free Vision implementation defines `TMenuStr` as `UnicodeString`. Its `TMenuBar.Draw` uses `CStrLen` and `MoveCStr`; the Unicode implementations iterate extended grapheme clusters and advance by display-cell width. Braille Pattern characters are single-cell BMP characters, so they can live in the existing menu label without replacing the menu renderer.

Upstream implementation references:
- [Free Vision Unicode menu source](https://gitlab.com/freepascal.org/fpc/source/-/blob/main/packages/fv/src/menus.inc)
- [Free Vision Unicode driver helpers](https://gitlab.com/freepascal.org/fpc/source/-/blob/main/packages/fv/src/drivers.inc)
- [Free Vision Unicode overview](https://wiki.freepascal.org/Free_Vision#Unicode_version)

## Runtime fallback

The Braille mark is the default. Font glyph availability cannot be inferred reliably from the Free Vision text-cell API, so the program exposes an explicit fallback rather than pretending to auto-detect font coverage:

- PowerShell launcher: `.\tui\run.ps1 -AsciiBrand`
- Executable: `LayaTui.exe --ascii-brand`

The fallback is the known-safe `o-o Vyshnia` text label. Both variants remain the first menu item; all menu commands and keyboard shortcuts are unchanged.

## Validation

`LayaTui --brand-selftest` checks that the Braille label occupies exactly 12 terminal cells (four mark cells, one gap, seven letters) and that the ASCII fallback occupies 11. CI runs this check on both the Windows x64 and Linux FPC 3.3.1 builds.

The self-test validates Free Vision's display-width calculation and the generated labels; it does not prove that every terminal font contains the Braille glyphs. Use the ASCII fallback when the mark appears as tofu or empty boxes.
