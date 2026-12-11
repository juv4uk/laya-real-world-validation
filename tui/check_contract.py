"""Source-contract checks for the Free Vision TUI/backend boundary."""
import ast
import unicodedata
from pathlib import Path

# Each Braille Pattern character encodes a 2x4 monochrome dot cell.
# Three candidate 8x4 marks are kept here as deterministic design fixtures.
BRAND_VARIANTS = {
    "A": ("...###..", "...#.#..", "..##.##.", ".###.###"),
    "B": ("...##...", "..#..#..", "..##.##.", ".###.###"),
    "C": ("....###.", "...#.#..", "..##.##.", ".###.###"),
}
BRAILLE_DOTS = {
    (0, 0): 1, (1, 0): 4,
    (0, 1): 2, (1, 1): 5,
    (0, 2): 3, (1, 2): 6,
    (0, 3): 7, (1, 3): 8,
}


def encode_braille(rows):
    assert len(rows) == 4, "brand marks must be four pixels high"
    assert all(len(row) == 8 for row in rows), "brand marks must be eight pixels wide"
    encoded = []
    for cell_x in range(0, 8, 2):
        bits = 0
        for (dot_x, dot_y), dot_number in BRAILLE_DOTS.items():
            if rows[dot_y][cell_x + dot_x] == "#":
                bits |= 1 << (dot_number - 1)
        encoded.append(chr(0x2800 + bits))
    return "".join(encoded)


BRAND_MARK = encode_braille(BRAND_VARIANTS["A"])
assert BRAND_MARK == "⢀⣼⢹⣄", "selected A sketch must match the integrated Braille mark"
assert len(BRAND_MARK) == 4, "the menu logo must occupy four character cells"
assert all(0x2800 <= ord(char) <= 0x28FF for char in BRAND_MARK)
assert all(unicodedata.east_asian_width(char) not in ("W", "F") for char in BRAND_MARK)
assert encode_braille(BRAND_VARIANTS["B"]) == "⢀⣮⢱⣄"
assert encode_braille(BRAND_VARIANTS["C"]) == "⢀⣴⢹⣅"
assert all(set("".join(rows)) <= {".", "#"} for rows in BRAND_VARIANTS.values())
assert len({encode_braille(rows) for rows in BRAND_VARIANTS.values()}) == 3

ROOT = Path(__file__).resolve().parents[1]
source = (ROOT / "real_world" / "serving" / "serve_profiles.py").read_text(encoding="utf-8")
ast.parse(source)
assert "def _load_questions" in source
assert 'elif self.path == "/schema"' in source
assert 'ap.add_argument("--device"' in source
assert "refusing non-loopback bind" in source

# Laya 0.6.0 exposes Router.loaded and Router.registered as properties.
# Calling either value as a function breaks /health and /load-/unload responses.
assert '"loaded": list(self.router.loaded)' in source
assert '"registered": self.router.registered' in source
assert "self.router.loaded()" not in source
assert "self.router.registered()" not in source
assert 'router_cfg.get("auto_load_default", True)' in source
assert 'self.load(default)' in source
assert '"default_profile": self.default_profile' in source
assert '"load_error": self.load_error' in source
assert '"model.safetensors"' in source
assert "The model weights are local files and are intentionally not stored in Git." in source

profiles = (ROOT / "real_world" / "serving" / "profiles.yaml").read_text(encoding="utf-8")
assert "default: laya-uk-tech-v1" in profiles, "the local technical profile must be the serving default"
assert "auto_load_default: true" in profiles, "the configured default must load on server startup"
assert "multilingual:" in profiles, "stock multilingual remains available as manual fallback"

tui = (ROOT / "tui" / "laya-tui.pas").read_text(encoding="utf-8")
menu = tui.split("procedure TLayaApp.InitMenuBar;", 1)[1].split(
    "procedure TLayaApp.InitStatusLine;", 1
)[0]
assert "NewSubMenu(BrandCaption" in menu, "Vyshnia must use the selected brand caption"
assert "BrandCaption := VYSHNIA_BRAND_MARK + ' ~V~yshnia'" in menu
assert "BrandCaption := 'o-o ~V~yshnia'" in menu, "ASCII fallback must remain available"
assert menu.index("NewSubMenu(BrandCaption") < menu.index(
    "NewSubMenu('~М~одель'"
) < menu.index("NewSubMenu('~З~апит'"), "brand menu must precede application menus"
assert "VYSHNIA_BRAND_MARK: UnicodeString = '⢀⣼⢹⣄';" in tui
assert "GetEnvironmentVariable('VYSHNIA_BRAND_TEXT')" in tui
assert "GetEnvironmentVariable('WT_SESSION')" in tui
assert "GetConsoleOutputCP = 65001" in tui
assert "LocaleValue := GetEnvironmentVariable('LC_ALL');" in tui
assert "LocaleValue := GetEnvironmentVariable('LC_CTYPE');" in tui
assert "LocaleValue := GetEnvironmentVariable('LANG');" in tui
assert "Pos('UTF-8', LocaleValue)" in tui
for preserved_key in ("kbF2", "kbF3", "kbF4", "kbF5", "kbF6", "kbF7", "kbAltX"):
    assert preserved_key in menu, f"preserved menu shortcut missing: {preserved_key}"
assert "NewItem('~П~ро Vyshnia Terminal'" in menu
assert "Vyshnia Terminal — Laya" in tui
http_get = tui.split("function HttpGet(const Path: string): UTF8String;", 1)[1].split(
    "function HttpPost(const Path: string; const Body: UTF8String): UTF8String;", 1
)[0]
http_post = tui.split(
    "function HttpPost(const Path: string; const Body: UTF8String): UTF8String;", 1
)[1].split("function ParseJson", 1)[0]
assert "Client.IOTimeout := 5000;" in http_get, "backend status/schema requests need a bounded 5s timeout"
assert "Client.IOTimeout := 1800000;" in http_post, "model load/predict requests need a long timeout"
for required in (
    "UDrivers",
    "UViews",
    "UMenus",
    "UDialogs",
    "UApp",
    "TApplication",
    "PListBox",
    "PButton",
    "ExecuteDialog",
    "HttpGet('/health')",
    "HttpGet('/schema')",
    "HttpPost('/load'",
    "HttpPost('/unload'",
    "HttpPost('/predict'",
    "procedure AskModel",
    "FDefaultProfile",
    "FStartupLoadError",
    "автоматично завантажено",
    "cmLayaCopy: CopyAnswer",
):
    assert required in tui, f"missing Free Vision TUI/backend contract token: {required}"

workflow = (ROOT / ".github" / "workflows" / "laya-tui-build.yml").read_text(encoding="utf-8")
assert "fpc-3.3.1.x86_64-linux.tar.gz" in workflow, "CI must install the FPC 3.3.1 Unicode Free Vision toolchain"
assert "concurrency:" not in workflow, "each push must retain its own workflow run"

print("Free Vision TUI/backend source contract: PASS")
