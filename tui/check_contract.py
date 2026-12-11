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
# The primary logo is an 8x4 raster encoded into four single-column Braille glyphs.
brand_pixels = (
    "....##..",
    "...##...",
    ".##..##.",
    ".###.###",
)
braille_bit = {
    (0, 0): 0, (0, 1): 1, (0, 2): 2, (0, 3): 6,
    (1, 0): 3, (1, 1): 4, (1, 2): 5, (1, 3): 7,
}
encoded_mark = ""
for cell_x in range(4):
    mask = 0
    for pixel_x in range(2):
        for pixel_y in range(4):
            if brand_pixels[pixel_y][cell_x * 2 + pixel_x] == "#":
                mask |= 1 << braille_bit[(pixel_x, pixel_y)]
    encoded_mark += chr(0x2800 + mask)

assert encoded_mark == "⢠⣔⢫⣄", "the approved 8x4 pixel raster must match the Braille mark"
assert len(encoded_mark) == 4, "the pixel mark must occupy four terminal columns"
assert "BRAND_MARK_BRAILLE = '⢠⣔⢫⣄'" in tui
assert "BRAND_MARK_ASCII = 'o-o'" in tui
assert "{$codepage utf8}" in tui, "Pascal source must remain UTF-8"
assert "function ShouldUseAsciiBrand: Boolean;" in tui
assert "GetEnvironmentVariable('WT_SESSION')" in tui
assert "GetEnvironmentVariable('LC_ALL')" in tui
assert "GetEnvironmentVariable('LC_CTYPE')" in tui
assert "GetEnvironmentVariable('LANG')" in tui
assert "GetEnvironmentVariable('TERM')" in tui
assert "GetEnvironmentVariable('VYSHNIA_BRAND')" in tui
assert "'--brand-ascii'" in tui and "'--brand-braille'" in tui

assert "function BrandMenuCaption: UnicodeString;" in tui
assert "Result := BRAND_MARK_BRAILLE + ' ~V~yshnia'" in tui
assert "Result := BRAND_MARK_ASCII + ' ~V~yshnia'" in tui
assert "Items := NewSubMenu(BrandMenuCaption" in menu
assert menu.index("Items := NewSubMenu(BrandMenuCaption") < menu.index(
    "NewSubMenu('~М~одель'"
) < menu.index("NewSubMenu('~З~апит'"), "brand menu must precede application menus"
assert "NewItem('~П~ро Vyshnia Terminal'" in menu
for key in ("kbF2", "kbF3", "kbF4", "kbF5", "kbF6", "kbF7", "kbAltX"):
    assert key in menu, f"menu hotkey was removed: {key}"
assert "cmLayaCopy" in menu, "F7 copy command must remain available"
assert "function BrandMenuCaption: UnicodeString;" in tui
assert "CStrLen(BrandMenuCaption) <> 12" in tui
assert "CStrLen(BrandMenuCaption) <> 11" in tui
assert "'--brand-selftest'" in tui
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
