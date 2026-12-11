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
assert "NewSubMenu(BrandCaption" in menu, "Vyshnia must be the leftmost brand menu"
assert menu.index("NewSubMenu(BrandCaption") < menu.index(
    "NewSubMenu('~М~одель'"
) < menu.index("NewSubMenu('~З~апит'"), "brand menu must precede application menus"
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

print("Free Vision TUI/backend source contract: PASS")


# --- Vyshnia brand mark -----------------------------------------------------
# Знак мусить бути справжнім піксельним (Braille), а не текстовою заглушкою,
# і мусить мати текстовий відшкодувальний варіант.
tui = (ROOT / "tui" / "laya-tui.pas").read_text(encoding="utf-8")

# Знак мусить бути саме трьома клітинками Braille з точними кодпойнтами.
# Перевіряємо кодпойнти, а не байти: так перевірка не залежить від того,
# як саме символ записано в джерелі.
import re as _re

_mark = _re.search(r"VYSHNIA_MARK = '([^']*)'", tui)
assert _mark is not None, "VYSHNIA_MARK must be a plain string literal"
_codepoints = [ord(ch) for ch in _mark.group(1)]
assert _codepoints == [0x28E4, 0x281A, 0x28E4], (
    f"the Vyshnia mark must be U+28E4 U+281A U+28E4, got "
    f"{' '.join('U+%04X' % cp for cp in _codepoints)}"
)
assert "VYSHNIA_MARK_ASCII = 'o-o'" in tui, "a plain-ASCII fallback is required"
assert "UseUnicodeMark" in tui, "the mark must be selectable at runtime"
assert "'--ascii'" in tui, "the --ascii switch must exist"
assert "LAYATUI_ASCII" in tui, "the LAYATUI_ASCII environment override must exist"

# Бренд-меню лишається найпершим елементом меню-бару.
brand_at = tui.index("NewSubMenu(BrandCaption")
for later in ("'~М~одель'", "'~З~апит'"):
    assert tui.index(later) > brand_at, "the Vyshnia menu must stay leftmost"

# Знак не сміє бути кольоровим emoji.
for forbidden in ("\U0001F352", "\U0001F343"):  # cherry, leaf
    assert forbidden not in tui, "the brand mark must not use colour emoji"

# Гарячі клавіші та пункти, які заборонено ламати.
for key in ("kbF2", "kbF3", "kbF4", "kbF5", "kbF6", "kbF7", "kbAltX"):
    assert key in tui, f"{key} must remain bound"
assert "~П~ро Vyshnia Terminal" in tui, "the About item must remain available"

print("Vyshnia brand mark contract: OK")


# --- Ширина меню: знак не сміє розсувати меню-бар -------------------------
# Free Vision міряє пункти через CTextWidth (menus.inc:1130), тобто
# відображуваною шириною, а не кількістю байтів. Перевіряємо саме її.
import unicodedata as _ud


def _display_width(text: str) -> int:
    total = 0
    for ch in text:
        total += 2 if _ud.east_asian_width(ch) in ("W", "F") else 1
    return total


def _visible(item: str) -> str:
    # '~X~' позначає гарячу клавішу; тильди у меню не показуються.
    return item.replace("~", "")


_brand_old = "o-o " + _visible("~V~yshnia")
_brand_new = _mark.group(1) + " " + _visible("~V~yshnia")
assert _display_width(_brand_new) == _display_width(_brand_old), (
    "the brand mark must not change the menu-bar width "
    f"({_display_width(_brand_old)} -> {_display_width(_brand_new)})"
)

_bar = (
    _display_width(_brand_new)
    + _display_width(_visible("~М~одель"))
    + _display_width(_visible("~З~апит"))
)
for narrow in (40, 60, 80):
    assert _bar < narrow, f"the menu bar ({_bar} cols) must fit a {narrow}-column terminal"

print(f"Menu bar width: {_bar} columns (unchanged by the mark)")
