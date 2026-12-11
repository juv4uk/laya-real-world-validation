# Vyshnia Terminal — brand mark study

Issue: [#19](https://github.com/juv4uk/laya-real-world-validation/issues/19)

## Constraint

The current brand is a single-line `PMenuBar` caption. A multiline raster would require increasing the menu-bar height and changing Free Vision layout/drawing; that is disproportionate for this small identity change. The practical target is a 6×4 monochrome pixel matrix packed into three single-column Unicode Braille cells. The icon therefore occupies exactly the same three terminal columns as the old `o-o` marker.

Braille Patterns U+2800–U+28FF are BMP code points. Each cell represents a 2×4 dot matrix; three cells provide a 6×4 one-bit canvas.

## Three exact sketches

`#` = ink, `.` = empty.

### A — side leaf, compact fork

```text
....##
...#..
..#.#.
##..##
```

Braille cells: `⣀⠔⣍` (U+28C0 U+2814 U+28CD). The right-side leaf is distinct, but the two fruit clusters are low and the overall mark is visually unbalanced.

### B — centered leaf, symmetrical pair

```text
..##..
...#..
..#.#.
.##.##
```

Braille cells: `⢀⡝⣄` (U+2880 U+285D U+28C4). The paired fruits are balanced; however, the centered leaf can read as a small crown rather than a leaf.

### C — broad leaf, forked stems, paired fruit

```text
....##
..###.
..#.#.
.##.##
```

Braille cells: `⢀⡖⣏` (U+2880 U+2856 U+28CF). The broad upper-right leaf reads more clearly, the two stems separate, and the two lower clusters remain balanced.

## Recommendation

Choose **C**: `#$2880#$2856#$28CF` in Pascal notation, rendered monochromatically by Unicode Free Vision. It is exactly three terminal cells wide. When Unicode cannot be assumed, use the three-column text fallback `o^o` (two fruits and a caret-shaped leaf) rather than a color emoji.

This is a compact terminal pixel mark, not a full multi-row raster logo. A larger 2-D identity can be developed later without changing this menu treatment.
