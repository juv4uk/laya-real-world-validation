"""Source-contract checks for the Free Vision TUI/backend boundary."""
import ast
from pathlib import Path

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
# The brand menu is built from the BrandMark constant, so the source no longer
# spells the mark inline. Assert the wiring instead of a literal, and check the
# mark itself below.
assert "NewSubMenu(BrandMark + ' ~V~yshnia'" in menu, (
    "Vyshnia must be the leftmost brand menu, built from BrandMark"
)
assert menu.index("NewSubMenu(BrandMark + ' ~V~yshnia'") < menu.index(
    "NewSubMenu('~М~одель'"
) < menu.index("NewSubMenu('~З~апит'"), "brand menu must precede application menus"
assert "NewItem('~П~ро Vyshnia Terminal'" in menu

# --- Brand mark -------------------------------------------------------------
import re

mark_unicode = re.search(r"BRAND_MARK_UNICODE\s*=\s*'([^']*)'", tui)
mark_ascii = re.search(r"BRAND_MARK_ASCII\s*=\s*'([^']*)'", tui)
assert mark_unicode, "BRAND_MARK_UNICODE must be declared"
assert mark_ascii, "BRAND_MARK_ASCII fallback must be declared"

MARK = mark_unicode.group(1)
FALLBACK = mark_ascii.group(1)

# The fallback has to be pure ASCII: that is its entire reason to exist.
assert FALLBACK.isascii(), "the fallback mark must be ASCII-only"
assert FALLBACK.strip(), "the fallback mark must not be empty"

# The mark is 1-bit pixel art in Unicode braille: one cell is a 2x4 canvas,
# so three cells give a 6x4 bitmap. That is why a pixel mark fits in a
# single-row menu bar at all.
BRAILLE_BASE = 0x2800
DOT_BITS = {(0, 0): 0x01, (0, 1): 0x02, (0, 2): 0x04, (1, 0): 0x08,
            (1, 1): 0x10, (1, 2): 0x20, (0, 3): 0x40, (1, 3): 0x80}


def decode_braille(text: str) -> list[str]:
    """Braille cells -> a list of pixel rows ('#' drawn, '.' empty)."""
    rows = [[] for _ in range(4)]
    for ch in text:
        code = ord(ch) - BRAILLE_BASE
        for (dx, dy), bit in DOT_BITS.items():
            rows[dy].append('#' if code & bit else '.')
    return [''.join(row) for row in rows]


assert all(BRAILLE_BASE <= ord(ch) <= BRAILLE_BASE + 0xFF for ch in MARK), (
    f"brand mark {MARK!r} must be braille pixel art (U+2800..U+28FF)"
)

# Every glyph must be one cell wide. Braille is East Asian Width = Neutral;
# Ambiguous-width glyphs (U+25CF, U+2534) render two cells in some terminals
# and shift the whole menu bar.
import unicodedata

for ch in MARK:
    width = unicodedata.east_asian_width(ch)
    assert width != 'A', (
        f"brand mark glyph {ch!r} is East Asian Width Ambiguous; "
        f"it may render two cells wide and break the menu layout"
    )

PIXELS = decode_braille(MARK)
EXPECTED = [
    '....##',   # leaf on the upper right
    '...#.#',   # stems
    '##..##',   # two cherries
    '##..##',
]
assert PIXELS == EXPECTED, (
    f"brand mark must draw a cherry pair with a leaf; decoded {PIXELS!r}"
)

# The menu title must keep exactly the width it had with the ASCII mark, so
# the brand change cannot shift the rest of the menu bar.
import unicodedata as _ud


def cell_width(text: str) -> int:
    return sum(2 if _ud.east_asian_width(ch) in "WF" else 1 for ch in text)


TITLE = f"{MARK} Vyshnia"
assert cell_width(TITLE) == 11, (
    f"brand title {TITLE!r} is {cell_width(TITLE)} cells wide; "
    f"it must stay 11 so the menu bar layout does not shift"
)

# The source must remain valid UTF-8: a mis-encoded byte would corrupt the
# Ukrainian labels that live in the same file.
(ROOT / "tui" / "laya-tui.pas").read_bytes().decode("utf-8")

# The fallback must be reachable from the command line and the environment.
assert "'--ascii-logo'" in tui, "--ascii-logo must exist"
assert "LAYA_TUI_ASCII" in tui, "LAYA_TUI_ASCII must exist"
assert "BrandMark := BRAND_MARK_ASCII" in tui, "the fallback must actually be applied"

# --- Vyshnia palette --------------------------------------------------------
# Turbo Vision indexes the TApplication palette from 1. Entries 2..7 are the
# menu bar and status line; 5 is the selected item and 7 its shortcut. The
# brand palette must touch exactly those two and leave the rest authentic.
assert "function GetPalette: PPalette; virtual;" in tui, (
    "GetPalette must be declared virtual inside TLayaApp"
)
assert "function TLayaApp.GetPalette: PPalette;" in tui, (
    "GetPalette must be implemented to supply the brand palette"
)
assert "BrandPalette := CAppColor;" in tui, (
    "the brand palette must start from the stock Turbo Vision palette"
)
assert "BrandPalette[5] := #$4F;" in tui, "entry 5 (selected item) must be re-tinted"
assert "BrandPalette[7] := #$4E;" in tui, "entry 7 (selected shortcut) must be re-tinted"

# Only entries 5 and 7 may be patched: anything else would silently repaint
# windows, dialogs or the desktop, which is not this change's business.
patched = set(re.findall(r"BrandPalette\[(\d+)\]\s*:=", tui))
assert patched == {"5", "7"}, f"unexpected palette entries patched: {sorted(patched)}"

# NO_COLOR must be honoured, and it must be applied after TApplication.Init,
# which auto-detects the display and would otherwise overwrite the choice.
assert "NO_COLOR" in tui, "NO_COLOR must be honoured"
assert "AppPalette := apBlackWhite;" in tui, "NO_COLOR must switch to the B&W palette"
assert "InitBrandPalette;" in tui, "InitBrandPalette must be called before MyApp.Init"
assert tui.index("InitBrandPalette;") < tui.index("MyApp.Init;"), (
    "the palette must be prepared before the application initialises"
)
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

print("Free Vision TUI/backend source contract: PASS")
