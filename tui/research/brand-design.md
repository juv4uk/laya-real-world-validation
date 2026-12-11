# Vyshnia Terminal — brand-mark design study

Base: 14821dfa1fa01c81d5aa0f9125dfae8d0287c5af

## Three compact sketches

### A. Braille 12×4 — recommended

A 12-column × 4-row, one-bit matrix. Each two-column slice is encoded into one Unicode Braille Pattern cell (2×4 dots), so the complete mark is six terminal cells wide and remains on the single menu row.

~~~text
..###.......
...#..#.....
..###..###..
.####..####.
~~~

# = foreground dot; . = unlit dot. The top three pixels form one leaf; the two lower lobes are the paired cherries; the two stems split from the leaf area.

Braille cells: ⢀⣽⡅⢢⣤⡀  
Code points: U+2880 U+28FD U+2845 U+28A2 U+28E4 U+2840.

**Small-size readability:** best of the three. It preserves two distinct fruit lobes and one leaf in six terminal columns. The dot shape is round, but monochrome and composed only of on/off pixels.

### B. Unicode block silhouette — alternative

~~~text
  ▄▀
 ▄██▄  ▄██▄
~~~

This needs two rows to preserve the stems and the fruit contour. The Free Vision menu title has one row only; compressing this into one row removes the stems/leaf distinction. It also relies on block glyph coverage and the font's cell geometry.

**Small-size readability:** medium when drawn in a dedicated two-line area; poor inside the actual menu bar. Rejected for the menu title.

### C. ASCII token — fallback only

~~~text
o-o
~~~

It is three cells wide, predictable in legacy terminals, and preserves the previous visible marker. It does not depict a leaf and does not look sufficiently like a cherry logo.

**Small-size readability:** stable, but weak brand recognition. Retain only as the no-special-glyph fallback.

## Recommendation

Use A by default and C as an explicit fallback. Do not use emoji, color, terminal graphics protocols, combining marks, or a custom owner-drawn menu bar. Six BMP Braille code points each occupy one terminal cell, keeping menu geometry predictable. Provide --brand-ascii and VYSHNIA_BRAND=ascii for fonts/terminals where Braille glyphs render as missing-glyph boxes.

The selected glyph is a proposed compact mark, not a claim that every terminal font has the required Braille glyphs. Interactive Windows Terminal appearance still needs visual acceptance on the target machine.
