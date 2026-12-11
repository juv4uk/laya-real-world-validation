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
assert '"profile_details": self.profile_details' in source
assert '"auto_task_detection": self.auto_task_detection' in source
assert 'self.profile_details = _profile_details(config)' in source
for field in ("source", "role", "description", "enabled"):
    assert field in source[source.index("def _profile_details"):source.index("def _jsonable")]
assert (ROOT / "scripts" / "test_health_metadata.py").is_file()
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
assert "kbF2" in tui and "kbF3" in tui and "kbF4" in tui
assert "kbF5" in tui and "kbF6" in tui and "kbF7" in tui and "kbAltX" in tui
assert "kbF8" in menu and "kbF9" in menu and "kbF10" in menu
assert "NewItem('Огляд ~с~хеми'" in menu
assert "NewItem('Сирий JSON прогнозу'" in menu
assert "NewItem('Метадані профілів'" in menu
assert "Vyshnia Terminal — Laya" in tui

status_view = (ROOT / "tui" / "status.pas").read_text(encoding="utf-8")
for field in ("device", "max_loaded", "loaded", "default_profile",
              "auto_load_default", "registered", "profiles", "load_error",
              "auto_task_detection", "profile_details"):
    assert field in status_view, f"status view must expose /health field {field}"
assert "!!! ПОМИЛКА ЗАВАНТАЖЕННЯ" in status_view
assert "source" in status_view and "role" in status_view
assert "description" in status_view and "enabled" in status_view

schema_view = (ROOT / "tui" / "schema_view.pas").read_text(encoding="utf-8")
for source_text in (status_view, schema_view):
    assert not any(0x2580 <= ord(char) <= 0x259F for char in source_text), (
        "status/schema views must not depend on block-drawing glyphs"
    )
assert "GET /schema" in schema_view
assert "criteria" in schema_view and "instructions" in schema_view and "type" in schema_view
assert "ОБРАНО МОДЕЛЛЮ" in schema_view
import importlib.util
schema_path = ROOT / "scripts" / "schema.py"
schema_spec = importlib.util.spec_from_file_location("laya_schema_contract", schema_path)
schema_module = importlib.util.module_from_spec(schema_spec)
schema_spec.loader.exec_module(schema_module)
assert len(schema_module.QUESTIONS["domain"]["criteria"]) == 6
assert len(schema_module.QUESTIONS["failure"]["criteria"]) == 8

# Every label key and description must come from /schema; none is copied into
# Pascal source. Derive the complete list from the canonical source of truth.
pascal_sources = tui + status_view + schema_view
for question in schema_module.QUESTIONS.values():
    for label, description in question["criteria"].items():
        assert label not in pascal_sources, (
            f"taxonomy label {label!r} must not be hardcoded in Pascal"
        )
        assert description not in pascal_sources, (
            f"taxonomy description for {label!r} must not be hardcoded in Pascal"
        )

for required in ("FHealthJSON", "FSchemaJSON", "FLastPredictionJSON",
                 "GetTickCount64", "Length(Raw)", "BuildHealthSummary",
                 "ShowSchemaView", "ShowRawPrediction", "FLastPredictionProfile"):
    assert required in tui, f"missing TUI completeness integration: {required}"
assert "status.ShowProfileDetails" in tui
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
