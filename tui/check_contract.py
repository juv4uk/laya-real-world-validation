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
def encode_braille(rows):
    """Encode four rows of a 6-pixel monochrome mark into three Braille cells."""
    assert len(rows) == 4 and all(len(row) == 6 for row in rows)
    dot_numbers = {
        (0, 0): 1, (1, 0): 4,
        (0, 1): 2, (1, 1): 5,
        (0, 2): 3, (1, 2): 6,
        (0, 3): 7, (1, 3): 8,
    }
    cells = []
    for cell_x in range(0, 6, 2):
        bits = 0
        for local_x in range(2):
            for y in range(4):
                if rows[y][cell_x + local_x] == "#":
                    bits |= 1 << (dot_numbers[(local_x, y)] - 1)
        cells.append(chr(0x2800 + bits))
    return "".join(cells)


brand_sketches = {
    "A": ["....##", "...#..", "..#.#.", "##..##"],
    "B": ["..##..", "...#..", "..#.#.", ".##.##"],
    "C": ["....##", "..###.", "..#.#.", ".##.##"],
}
expected_braille = {
    "A": "\\u28c0\\u2814\\u28cd",
    "B": "\\u2880\\u285d\\u28c4",
    "C": "\\u2880\\u2856\\u28cf",
}
for name, rows in brand_sketches.items():
    encoded = encode_braille(rows)
    assert encoded == expected_braille[name], f"Braille encoding mismatch for sketch {name}"
    assert len(encoded) == 3, f"sketch {name} must occupy exactly three terminal cells"

menu = tui.split("procedure TLayaApp.InitMenuBar;", 1)[1].split(
    "procedure TLayaApp.InitStatusLine;", 1
)[0]
assert "NewSubMenu(VyshniaBrandMenuTitle, hcNoContext" in menu, "Vyshnia must use the dynamic brand caption"
assert "NewSubMenu('o-o ~V~yshnia'" not in menu, "temporary marker must be removed"
assert menu.index("NewSubMenu(VyshniaBrandMenuTitle") < menu.index(
    "NewSubMenu('~М~одель'"
) < menu.index("NewSubMenu('~З~апит'"), "brand menu must precede Model and Query"
assert "NewItem('~П~ро Vyshnia Terminal'" in menu, "About item must remain available"
assert "VYSHNIA_MARK_UNICODE: UnicodeString = #$2880#$2856#$28CF;" in tui
assert "VYSHNIA_MARK_ASCII: UnicodeString = 'o^o';" in tui
assert "function VyshniaBrandMenuTitle: UnicodeString;" in tui
assert "GetEnvironmentVariable('VYSHNIA_MARK')" in tui
assert "GetEnvironmentVariable('WT_SESSION')" in tui
assert "GetEnvironmentVariable('LC_ALL')" in tui
assert "GetEnvironmentVariable('LC_CTYPE')" in tui
assert "GetEnvironmentVariable('LANG')" in tui
assert "GetEnvironmentVariable('TERM')" in tui
assert "Vyshnia Terminal — Laya" in tui

for shortcut in (
    "kbF2, cmLayaRefresh",
    "kbF3, cmLayaAsk",
    "kbF4, cmLayaSelect",
    "kbF5, cmLayaLoad",
    "kbF6, cmLayaUnload",
    "kbF7, cmLayaCopy",
    "kbAltX, cmQuit",
):
    assert shortcut in tui, f"existing shortcut must remain: {shortcut}"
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
