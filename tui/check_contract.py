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
assert "NewSubMenu('o-o ~V~yshnia'" in menu, "Vyshnia must be the leftmost brand menu"
assert menu.index("NewSubMenu('o-o ~V~yshnia'") < menu.index(
    "NewSubMenu('~М~одель'"
) < menu.index("NewSubMenu('~З~апит'"), "brand menu must precede application menus"
assert "NewItem('~П~ро Vyshnia Terminal'" in menu
assert "Vyshnia Terminal — Laya" in tui
# --- Повнота даних про модель ---------------------------------------------
status_src = (ROOT / "tui" / "status.pas").read_text(encoding="utf-8")
schema_src = (ROOT / "tui" / "schema_view.pas").read_text(encoding="utf-8")

assert "StatusView" in tui and "SchemaView" in tui, (
    "the status and schema units must be wired into the TUI"
)

# Every /health field must reach the screen. The list mirrors the API, so a
# dropped field fails the build instead of silently disappearing again.
for field in ("device", "max_loaded", "default_profile", "auto_load_default",
              "registered", "load_error", "loaded", "profiles"):
    assert field in tui or field in status_src, (
        f"/health field {field!r} is fetched but never shown"
    )

# load_error must be rendered, not merely stored: it is the one field whose
# absence leaves the user with an unexplained failure.
assert "ПОМИЛКА ЗАВАНТАЖЕННЯ" in status_src, (
    "load_error must be rendered visibly, not kept in a log"
)
assert "Помилка:" in status_src, "the status panel must always show an error row"

# The schema view must not hardcode any label name: /schema is the only
# source of truth. A Cyrillic or snake_case literal here would be a duplicate.
import re as _re
_label_literals = _re.findall(r"'([a-z_]{3,})'", schema_src)
_known_ok = {"type", "description", "instructions", "criteria", "questions"}
assert not (set(_label_literals) - _known_ok), (
    f"schema_view.pas hardcodes label text {set(_label_literals) - _known_ok}; "
    f"labels must come from /schema"
)

# Prediction details: profile, elapsed time and response size.
assert "BuildPredictionLines" in status_src, "prediction details must exist"
for part in ("Профіль:", "Час відповіді:", "Розмір:"):
    assert part in status_src, f"prediction details must show {part!r}"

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
