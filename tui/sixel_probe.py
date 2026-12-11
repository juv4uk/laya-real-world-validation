"""Вимірювач вартості Sixel: власний енкодер, нуль залежностей.

Навіщо. Документ docs/SIXEL-RESEARCH.uk.md містить числа. Цей скрипт їх
відтворює, щоб їх можна було перевірити, а не приймати на віру.

    python tui/sixel_probe.py

Нічого не малює в терміналі — лише рахує байти. Рендеринг Sixel цим
скриптом НЕ перевіряється.
"""


def encode(pixels, palette, width, height):
    """pixels[y][x] = індекс кольору. palette = [(r, g, b), ...] у 0..255."""
    out = [f'\x1bP0;0;0q"1;1;{width};{height}']
    for index, (red, green, blue) in enumerate(palette):
        out.append(
            f"#{index};2;{red * 100 // 255};{green * 100 // 255};{blue * 100 // 255}"
        )
    # Sixel малює смугами по 6 рядків; остання смуга може бути неповною.
    for band in range(0, height, 6):
        first = True
        for colour in range(len(palette)):
            columns = []
            for x in range(width):
                bits = 0
                for dy in range(6):
                    y = band + dy
                    if y < height and pixels[y][x] == colour:
                        bits |= 1 << dy
                columns.append(bits)
            if not any(columns):
                continue
            if not first:
                out.append("$")
            first = False
            out.append(f"#{colour}")
            index = 0
            while index < width:
                run_end = index
                while run_end < width and columns[run_end] == columns[index]:
                    run_end += 1
                count = run_end - index
                char = chr(0x3F + columns[index])
                # Повтор коротший за 4 символи дорожчий за самі символи.
                out.append(f"!{count}{char}" if count > 3 else char * count)
                index = run_end
        out.append("-")
    out.append("\x1b\\")
    return "".join(out)


def grid_to_pixels(grid, on=1, off=0):
    return [[on if char == "#" else off for char in row] for row in grid]


def measure(name, grid, palette):
    width, height = len(grid[0]), len(grid)
    data = encode(grid_to_pixels(grid), palette, width, height)
    size = len(data.encode("latin-1"))
    print(f"  {name:32} {width}×{height} px  {len(palette)} кол.  {size:5} Б")
    return size


def disc(size):
    """Проста фігура для порівняння: коло, щоб RLE працював реалістично."""
    radius = size / 2 - 1
    pixels = []
    for y in range(size):
        row = []
        for x in range(size):
            inside = (x - size / 2 + 0.5) ** 2 + (y - size / 2 + 0.5) ** 2 <= radius**2
            row.append(1 if inside else 0)
        pixels.append(row)
    return pixels


CHERRY_10x4 = [
    "....##....",
    "..#.#.#.#.",
    ".###..###.",
    ".###..###.",
]

BINARY_PALETTE = [(0, 0, 0), (255, 255, 255)]


def main():
    print("=== ВАРТІСТЬ SIXEL ===")
    mark = measure("Знак вишні", CHERRY_10x4, BINARY_PALETTE)
    measure("Одна точка 1×1", ["#"], [(255, 255, 255)])
    measure("Сплеш 32×32", [
        "".join("#" if (x - 16) ** 2 + (y - 16) ** 2 <= 180 else "." for x in range(32))
        for y in range(32)
    ], BINARY_PALETTE)

    print("\n=== ГЛИБИНА КОЛЬОРУ (10×4) ===")
    for colours in (2, 4, 8):
        palette = [(i * 255 // max(1, colours - 1),) * 3 for i in range(colours)]
        data = encode(grid_to_pixels(CHERRY_10x4), palette, 10, 4)
        print(f"  {colours:2} кольорів → {len(data.encode('latin-1')):4} Б")

    print("\n=== ПОРІВНЯННЯ З BRAILLE ===")
    braille = "⢠⣦⠋⣦⡆"
    utf8 = len(braille.encode("utf-8"))
    print(f"  braille {braille} = {len(braille)} симв. = {utf8} Б UTF-8")
    print(f"  sixel 10×4 = {mark} Б")
    print(f"  різниця ×{mark / utf8:.1f}")

    print("\n=== ТОЧКА ПЕРЕХОДУ ===")
    print("  розмір    sixel    braille   вигідніше")
    for size in (4, 8, 10, 16, 20, 24, 32, 48):
        pixels = disc(size)
        sixel = len(encode(pixels, BINARY_PALETTE, size, size).encode("latin-1"))
        # Braille: (size/2) клітинок завширшки × ceil(size/4) рядків, 3 байти UTF-8 кожен.
        braille_bytes = (size // 2) * ((size + 3) // 4) * 3
        winner = "sixel" if sixel < braille_bytes else "braille"
        print(f"  {size:2}×{size:<3}  {sixel:6} Б  {braille_bytes:7} Б   {winner}")

    print("\nРендеринг не перевіряється: скрипт лише рахує байти.")


if __name__ == "__main__":
    main()
