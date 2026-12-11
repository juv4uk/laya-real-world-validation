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
# spells the mark inline. Assert the wiring here and the mark itself below.
assert "NewSubMenu(BrandMark," in menu, (
    "Vyshnia must be the leftmost brand menu, built from BrandMark alone"
)
assert "~V~yshnia" not in menu, (
    "the brand menu carries the mark alone, without a side label"
)
assert menu.index("NewSubMenu(BrandMark,") < menu.index(
    "NewSubMenu('~М~одель'"
) < menu.index("NewSubMenu('~З~апит'"), "brand menu must precede application menus"
assert "NewItem('~П~ро Vyshnia Terminal'" in menu

# --- Brand mark -------------------------------------------------------------
import re

mark_match = re.search(r"BRAND_MARK\s*=\s*'([^']*)'", tui)
assert mark_match, "BRAND_MARK must be declared"
MARK = mark_match.group(1)

# The mark is the cherry on the cake: brackets read as the cake surface and the
# `o` as the cherry sitting on it.
assert MARK == "(o)", f"unexpected brand mark {MARK!r}"
assert len(MARK) == 3, "the brand mark must stay three cells wide"
assert MARK[0] == "(" and MARK[2] == ")", "the cake surface must bracket the cherry"
assert MARK[1] == "o", "the cherry must be the `o` between the brackets"

# Pure ASCII is the whole point: it removes the tofu-box risk entirely, so no
# separate text fallback path is needed for the primary mark.
assert MARK.isascii(), "the brand mark must be pure ASCII"
assert MARK.isprintable(), "the brand mark must be printable"

# The previous mark stays reachable for comparison and rollback.
assert "BRAND_MARK_LEGACY" in tui, "the previous mark must stay available"
assert "'--legacy-logo'" in tui, "--legacy-logo must exist"
assert "BrandMark := BRAND_MARK_LEGACY" in tui, "the legacy mark must actually be applied"
assert "BrandMark := BRAND_MARK;" in tui, "the brand mark must be the default"

# --- About window -----------------------------------------------------------
# The full drawing lives in the About dialog, not in the menu bar, because the
# menu bar is one row tall. It must stay pure ASCII for the same reason the
# mark does: no font may turn it into tofu.
art_match = re.search(r"ABOUT_ART\s*=\s*(.+?);\n", tui, re.S)
assert art_match, "ABOUT_ART must be declared"
ART = art_match.group(1)
assert ART.isascii(), "the About drawing must be pure ASCII"

art_rows = re.findall(r"'((?:[^']|'')*)'", ART)
assert len(art_rows) >= 8, f"the About drawing must be at least 8 rows, got {len(art_rows)}"
unpacked = [row.replace("''", "'") for row in art_rows]
assert all(len(row) <= 20 for row in unpacked), "the About drawing must fit the dialog width"
assert any("( o )" in row for row in unpacked), "the drawing must show the cherry"
assert any("/===" in row for row in unpacked), "the drawing must show the cake"

about = tui.split("procedure TLayaApp.ShowAbout;", 1)[1].split(
    "procedure TLayaApp.HandleEvent", 1
)[0]
assert "New(PDialog," in about, "About must open a real dialog window"
assert "UnicodeString(ABOUT_ART)" in about, "the dialog must render the drawing"
assert "ExecView(Dialog)" in about, "the dialog must be shown modally"
assert "Dispose(Dialog, Done)" in about, "the dialog must be freed"
# The About entry must remain reachable from the brand menu.
assert "cmLayaAbout" in menu, "the About entry must stay in the brand menu"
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
