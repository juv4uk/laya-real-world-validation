# Vyshnia Terminal — brand pixel study

Base: `14821dfa1fa01c81d5aa0f9125dfae8d0287c5af`.

## Three compact sketches

All variants are monochrome 1-bit rasters, 8 columns × 4 rows. A filled cell is `#`, an empty cell is `.`. Each pair of columns is encoded as one Unicode Braille Pattern cell, so an 8×4 raster occupies four terminal columns.

### A — centered leaf, branching stems (recommended)

```text
....##..
...##...
.##..##.
.###.###
```

Braille: `⢠⣔⢫⣄` (U+28A0 U+28D4 U+28AB U+28C4).

The leaf sits over the central stem; the two small rounded/pear-shaped fruits balance left and right. It reads most clearly at four terminal columns.

### B — diagonal leaf / moving branch

```text
.....##.
....##..
.##..##.
.###.###
```

Braille: `⢠⣄⢺⣅` (U+28A0 U+28C4 U+28BA U+28C5).

The leaf leans to the right and gives the branch motion. The left side looks slightly detached at very small size; weaker symmetry than A.

### C — side leaf / compact pair

```text
.#......
.##.....
..##.##.
.###.###
```

Braille: `⢘⣦⢠⣄` (U+2898 U+28E6 U+28A0 U+28C4).

The leaf moves to the left edge. At a glance it can resemble a pair of berries with a stray mark rather than two cherries connected to one branch.

## Comparison

| Variant | Readability at 4 terminal columns | Recognition | Main drawback |
|---|---|---|---|
| A | High | Two fruits + central branching stem + one leaf | Deliberately geometric rather than botanical |
| B | Medium | Two fruits and angled leaf | Visual weight is shifted right |
| C | Low–medium | Pair is visible | Leaf/stem connection is ambiguous |

## Recommendation

Use A as the primary mark. Its 8×4 pixel raster maps to four single-column Braille glyphs, keeping the full menu label at 12 cells (`⢠⣔⢫⣄ Vyshnia`)—only one cell wider than the legacy `o-o Vyshnia`.

Use the existing `o-o` text as the fallback. It remains plain ASCII and preserves menu geometry on terminals/fonts where Braille glyphs are missing. Never use emoji, color, shadows, gradients, or a new image/font dependency.

## Encoding note

Braille Patterns are used as a compact 2×4 pixel carrier, not as linguistic Braille. Raster-to-codepoint mapping follows Unicode Braille dot order (left column dots 1,2,3,7; right column 4,5,6,8). The matrix above is authoritative; the emitted characters are derived from it.
