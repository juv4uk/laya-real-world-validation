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

# Extended health payload must be read-only configuration projection.
assert "def _profile_details" in source
assert '"profile_details": self.profile_details' in source
assert '"auto_task_detection": self.auto_task_detection' in source
assert "self.profile_details = _profile_details(profiles)" in source
assert "self.auto_task_detection = bool(router_cfg.get(\"auto_task_detection\", False))" in source
assert 'for key in ("source", "role", "description", "enabled")' in source
assert "_jsonable(spec[key])" in source
assert "if key in spec" in source
assert '"enabled": bool(spec.get("enabled", True))' not in source
backend_tests = (ROOT / "scripts" / "test_profile_health.py").read_text(encoding="utf-8")
assert '"profile_details"' in backend_tests
assert "disabled-control" in backend_tests
assert "test_absent_metadata_keys_are_not_invented" in backend_tests

# Health screen renders every field; a failing load is first and therefore visible
# immediately after a refresh rather than being buried in the status log.
status_view = (ROOT / "tui" / "status.pas").read_text(encoding="utf-8")
assert "procedure PopulateHealthPanel" in status_view
assert "!!! load_error: " in status_view
assert status_view.index("!!! load_error: ") < status_view.index("device: ")
for field in (
    "max_loaded", "device", "default_profile", "auto_load_default",
    "load_error", "loaded", "registered", "profiles",
    "auto_task_detection", "profile_details",
):
    assert field in status_view, f"status view must expose {field}"
for metadata in ("source", "role", "description", "enabled"):
    assert metadata in status_view, f"profile detail view must expose {metadata}"

# Schema labels and descriptions are data, not duplicated Pascal constants.
schema_spec = __import__("importlib.util").util.spec_from_file_location(
    "canonical_laya_schema", ROOT / "scripts" / "schema.py"
)
schema_module = __import__("importlib.util").util.module_from_spec(schema_spec)
schema_spec.loader.exec_module(schema_module)
assert set(schema_module.QUESTIONS) == {"domain", "failure"}
assert len(schema_module.QUESTIONS["domain"]["criteria"]) == 6
assert len(schema_module.QUESTIONS["failure"]["criteria"]) == 8
schema_view = (ROOT / "tui" / "schema_view.pas").read_text(encoding="utf-8")
assert "TJSONObject(Criteria).Names[I]" in schema_view
assert "TJSONObject(Criteria).Items[I]" in schema_view
assert "JsonText(Question, 'type'" in schema_view
assert "JsonText(Question, 'instructions'" in schema_view
assert "Choice = LabelName" in schema_view
pascal_units = list((ROOT / "tui").glob("*.pas"))
for unit_path in pascal_units:
    unit_source = unit_path.read_text(encoding="utf-8")
    for question in schema_module.QUESTIONS.values():
        for label, description in question["criteria"].items():
            assert label not in unit_source, (
                f"{unit_path.name} must not duplicate schema label {label!r}"
            )
            assert description not in unit_source, (
                f"{unit_path.name} must not duplicate schema description {description!r}"
            )

# The current TUI uses textual markers only; it must not depend on block glyph rendering.
for unit_name, unit_source in (
    ("laya-tui.pas", tui),
    ("status.pas", status_view),
    ("schema_view.pas", schema_view),
):
    assert not any(chr(0x2580) <= char <= chr(0x259F) for char in unit_source), (
        f"{unit_name} must not require Unicode block glyphs; keep text/ASCII markers"
    )

# Integration consumes the two dedicated modules and retains old key bindings.
assert "status, schema_view" in tui, "TUI must link the status and schema units by their filenames"
assert "PopulateHealthPanel(FHealthList" in tui
assert "ShowHealthDetails(Data, FSelectedProfile)" in tui
assert "ShowSchemaView(SchemaData, AnswersData)" in tui
assert "ShowRawJsonView(FLastRawJson" in tui
assert "PredictStarted := GetTickCount64" in tui
assert "FLastPredictElapsedMs := Int64(GetTickCount64 - PredictStarted)" in tui
assert "FLastPredictBytes := Length(Raw)" in tui
assert "FLastPredictProfile := Profile" in tui
load_method = tui.split("procedure TLayaApp.LoadSelectedProfile;", 1)[1].split(
    "procedure TLayaApp.UnloadSelectedProfile;", 1
)[0]
assert "RefreshBackend;" in load_method, "F5 failures must re-read /health to expose load_error"
assert "if FStartupLoadError <> '' then" in load_method
assert "kbF8, cmLayaSchema" in tui
assert "kbF9, cmLayaRawJson" in tui
assert "kbF11, cmLayaHealth" in tui
assert "kbF2, cmLayaRefresh" in tui
assert "kbF3, cmLayaAsk" in tui
assert "kbF4, cmLayaSelect" in tui
assert "kbF5, cmLayaLoad" in tui
assert "kbF6, cmLayaUnload" in tui
assert "kbF7, cmLayaCopy" in tui
assert "kbAltX, cmQuit" in tui

validation_workflow = (ROOT / ".github" / "workflows" / "validation-selftest.yml").read_text(encoding="utf-8")
assert "python scripts/test_profile_health.py" in validation_workflow

workflow = (ROOT / ".github" / "workflows" / "laya-tui-build.yml").read_text(encoding="utf-8")
assert "fpc-3.3.1.x86_64-linux.tar.gz" in workflow, "CI must install the FPC 3.3.1 Unicode Free Vision toolchain"

print("Free Vision TUI/backend source contract: PASS")
