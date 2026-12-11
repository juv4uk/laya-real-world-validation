# Vyshnia Terminal — Brand Designer report

Base: `14821dfa1fa01c81d5aa0f9125dfae8d0287c5af`

## Three compact menu sketches

The menu bar is one terminal row high. Therefore the mark must encode its vertical pixel structure inside single-column glyphs rather than occupy multiple terminal rows.

### A — ASCII text fallback (3 columns)

```text
o-o
```

Pros: deterministic on essentially every terminal and font. Cons: it does not communicate two cherries plus a leaf; this is compatibility fallback only, not the primary identity.

### B — geometric Unicode glyphs (5 columns)

```text
●╲╱●
```

Pros: two solid fruit shapes and converging stems are immediately visible. Cons: the leaf is not sufficiently explicit; glyph outlines and diagonals vary by font, and some terminals may substitute a fallback font.

### C — Braille 1-bit raster mark (3 columns) — recommended

```text
⣰⠛⣆ Vyshnia
```

The three Braille Patterns each encode a 2×4 pixel cell. Together they form this exact 6×4 bitmap (1 = foreground dot, 0 = background):

```text
..##..
.####.
.#..#.
##..##
```

Interpretation: the upper diamond is one leaf; the short central branch separates into two stems; the two lower clusters are the paired cherries. There is no antialiasing, colour, gradient, shadow or external image dependency.

Braille code points, left to right:

| Cell | Code point | Glyph |
|---|---:|---|
| 1 | U+28F0 | ⣰ |
| 2 | U+281B | ⠛ |
| 3 | U+28C6 | ⣆ |

Cell mapping uses the Unicode Braille dot order (left column dots 1,2,3,7; right column dots 4,5,6,8). Each Braille pattern is one terminal cell in a fixed-width terminal, so the mark consumes exactly three menu columns.

## Readability comparison

| Candidate | Width | Pair of cherries | Leaf | Menu reliability |
|---|---:|---|---|---|
| A — ASCII `o-o` | 3 | weak | no | highest |
| B — geometric | 5 | strong | weak/implicit | medium; font-dependent |
| C — Braille raster | 3 | strong at 6×4 | explicit | high with a Braille-capable mono font; explicit ASCII override otherwise |

## Recommendation

Use C by default in Unicode Free Vision, retaining the existing ASCII `o-o` representation as an explicit fallback. The fallback is selected with `VYSHNIA_BRAND_MARK=ascii`; the TUI must not attempt to infer font glyph coverage from UTF-8 or terminal identity because that would be a false-positive capability test.

Do not use a colour emoji, external bitmap, custom font, or a multi-row child view: the one-row menu bar cannot display a vertical logo without redesigning its layout.

No source file, model, API, licence or third-party asset is modified by this design report.
