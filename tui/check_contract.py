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
assert "NewSubMenu(VyshniaMenuCaption, hcNoContext" in menu, "Vyshnia must use the native menu caption as the leftmost item"
assert menu.index("NewSubMenu(VyshniaMenuCaption") < menu.index(
    "NewSubMenu('~М~одель'"
) < menu.index("NewSubMenu('~З~апит'"), "brand menu must precede application menus"
assert "NewItem('~П~ро Vyshnia Terminal'" in menu
assert "Vyshnia Terminal — Laya" in tui

# The chosen logo is a literal 1-bit 8x4 mask carried by four one-cell Braille glyphs.
import re
mark_match = re.search(
    r"VYSHNIA_MENU_CAPTION_BRAILLE\s*=\s*'([^']*)'", tui
)
assert mark_match, "the native Braille brand caption must be declared"
mark = mark_match.group(1).split(" ", 1)[0]
assert len(mark) == 4, "the compact logo must use four Braille cells"
assert all(0x2800 <= ord(char) <= 0x28FF for char in mark), "logo must use Braille Pattern code points"
dot_bits = ((0x01, 0x08), (0x02, 0x10), (0x04, 0x20), (0x40, 0x80))
decoded_rows = []
for row in range(4):
    line = ""
    for char in mark:
        value = ord(char) - 0x2800
        for col, bit in enumerate(dot_bits[row]):
            line += "#" if value & bit else "."
    decoded_rows.append(line)
assert decoded_rows == [
    "....##..",
    "...###..",
    "..##.##.",
    ".###.###",
], "Braille code points must decode to the ratified 8x4 pixel mark"
assert "VYSHNIA_ASCII_BRAND" in tui, "an explicit ASCII fallback must be available"
assert "GetConsoleOutputCP = 65001" in tui, "Windows must check UTF-8 console output"
assert "LC_ALL" in tui and "LC_CTYPE" in tui and "TERM" in tui, "Linux locale/terminal fallback checks must exist"
for shortcut in ("kbF2", "kbF3", "kbF4", "kbF5", "kbF6", "kbF7", "kbAltX"):
    assert shortcut in tui, f"existing shortcut must remain present: {shortcut}"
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
