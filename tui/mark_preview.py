"""Перевірка знака Vyshnia: піксельна сітка → braille → назад у пікселі.

Навіщо. Braille-клітинка вміщає рівно 4 рядки пікселів. П'ятий рядок
загубився б МОВЧКИ — знак виглядав би обрізаним, і ніщо б не впало.
Цей скрипт ловить таку помилку: він кодує сітку, декодує назад і порівнює.

    python tui/mark_preview.py

Нічого не малює в терміналі — друкує пікселі як решітку.
"""

import re
from pathlib import Path

# Кожен біт — одна точка в клітинці 2x4. Порядок стандартний (Unicode 6-dot + 7,8).
DOTS = {
    (0, 0): 0x01, (0, 1): 0x02, (0, 2): 0x04,
    (1, 0): 0x08, (1, 1): 0x10, (1, 2): 0x20,
    (0, 3): 0x40, (1, 3): 0x80,
}
REVERSE = {bit: offset for offset, bit in DOTS.items()}

# Сітка знака. Мусить збігатися з BRAND_BRAILLE у tui/laya-tui.pas.
MARK = [
    "...#..",
    "...#.#",
    ".#####",
    ".#####",
]


def pad(grid):
    width = max(len(row) for row in grid)
    if width % 2:
        width += 1
    return [row.ljust(width, ".") for row in grid]


def encode(grid):
    grid = pad(grid)
    height, width = len(grid), len(grid[0])
    assert height <= 4, (
        f"рядків {height} > 4: клітинка braille вміщає лише 4, "
        f"рядки нижче за четвертий зникнуть мовчки"
    )
    out = []
    for cell in range(0, width, 2):
        bits = 0
        for (dx, dy), bit in DOTS.items():
            if dy < height and grid[dy][cell + dx] == "#":
                bits |= bit
        out.append(chr(0x2800 + bits))
    return "".join(out)


def decode(text, width, height):
    grid = [["."] * width for _ in range(height)]
    for index, char in enumerate(text):
        bits = ord(char) - 0x2800
        for bit, (dx, dy) in REVERSE.items():
            if bits & bit and dy < height:
                grid[dy][index * 2 + dx] = "#"
    return ["".join(row) for row in grid]


def main():
    grid = pad(MARK)
    mark = encode(grid)
    back = decode(mark, len(grid[0]), len(grid))

    print("=== ЗНАК VYSHNIA ===")
    for row in grid:
        print("  " + "".join("██" if cell == "#" else "  " for cell in row))
    print()
    print(f"  braille:   {mark}   ({len(mark)} клітинок, {len(grid[0])}×{len(grid)} пікселів)")
    print(f"  codepoints: {' '.join(f'U+{ord(char):04X}' for char in mark)}")
    print(f"  меню:      {mark} Vyshnia")
    print()

    if back != grid:
        print("  ПОМИЛКА: зворотне декодування не збігається з сіткою")
        for original, restored in zip(grid, back):
            if original != restored:
                print(f"    було:  {original}")
                print(f"    стало: {restored}")
        raise SystemExit(1)

    print("  Зворотне декодування: ТОЧНО — жоден піксель не загублено")

    # Звірка з джерелом: константа в Pascal мусить кодувати САМЕ ЦЮ сітку.
    source = (Path(__file__).resolve().parent / "laya-tui.pas").read_text(encoding="utf-8")
    line = next(row for row in source.splitlines() if "BRAND_BRAILLE" in row)
    declared = "".join(
        chr(int(code, 16)) for code in re.findall(r"#\$([0-9A-Fa-f]{4})", line)
    )
    if declared != mark:
        print(f"  ПОМИЛКА: у laya-tui.pas {declared!r}, а сітка дає {mark!r}")
        raise SystemExit(1)
    print("  Константа в laya-tui.pas: збігається")


if __name__ == "__main__":
    main()
