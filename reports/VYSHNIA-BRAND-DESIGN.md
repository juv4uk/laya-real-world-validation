# Vyshnia Terminal — Brand Designer report

Base: `14821dfa1fa01c81d5aa0f9125dfae8d0287c5af`

## Three 1-bit sketches

All concepts are monochrome 8×4 pixel rasters. Each pair of raster columns is encoded into one Unicode Braille Pattern cell. The four cells therefore occupy exactly four terminal columns before the word `Vyshnia`.

### A — centered leaf with balanced cherries (recommended)

```text
....##..
...##...
.##..##.
.###.###
```

Braille: `⢠⣔⢫⣄` (U+28A0 U+28D4 U+28AB U+28C4).

The leaf is centered above a shared branch; the two lower fruit shapes are balanced. Strongest recognition and silhouette at four columns.

### B — diagonal leaf / moving branch

```text
.....##.
....##..
.##..##.
.###.###
```

Braille: `⢠⣄⢺⣅` (U+28A0 U+28C4 U+28BA U+28C5).

The angled leaf adds movement but makes the left edge feel less connected at very small sizes.

### C — side leaf / compact pair

```text
.#......
.##.....
..##.##.
.###.###
```

Braille: `⢘⣦⢠⣄` (U+2898 U+28E6 U+28A0 U+28C4).

The fruits remain visible, but the leaf can look like a detached mark instead of part of the shared stem.

## Comparison

| Variant | Footprint | Recognition | Small-size assessment |
|---|---:|---|---|
| A | 4 cells | Two fruits, joined stems, one leaf | High; balanced silhouette |
| B | 4 cells | Pair plus angled leaf | Medium; visual weight shifts right |
| C | 4 cells | Pair and side leaf | Low–medium; leaf/stem connection ambiguous |

## Recommendation

Choose A: `⢠⣔⢫⣄ Vyshnia`. It is a 1-bit 8×4 raster, not an emoji or colored pictogram. Each Braille cell represents 2×4 foreground/background dots; the exact matrix above is the canonical artwork.

Keep `o-o` as the plain ASCII fallback. The fallback has the same three-character width as the old placeholder, while the chosen mark takes four columns, only one more than the old prefix.

## Rendering notes

Braille Patterns are a compact raster carrier, not intended to be read as linguistic Braille. The app can select the fallback with `--brand-ascii` or `VYSHNIA_BRAND=ascii`; use `--brand-braille` to force the raster mark. Font coverage cannot be reliably inferred by the TUI.

No source code, model, backend, API, dependency, licence or third-party asset is changed by this design report.
