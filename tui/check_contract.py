"""Source-contract checks for the Free Vision TUI/backend boundary.

The canonical taxonomy is loaded from scripts/schema.py at test time. Pascal
must consume /schema JSON dynamically and must not duplicate label names or text.
"""
import ast
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
source = (ROOT / "real_world" / "serving" / "serve_profiles.py").read_text(encoding="utf-8")
ast.parse(source)
assert "def _load_questions" in source
assert 'elif self.path == "/schema"' in source
assert 'ap.add_argument("--device"' in source
assert "refusing non-loopback bind" in source

# Router.loaded / registered are properties, not methods.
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
assert "def _profile_details" in source
assert "def _auto_task_detection" in source
assert 'self.profile_details = _profile_details(config)' in source
assert 'self.auto_task_detection = _auto_task_detection(config)' in source
assert '"model.safetensors"' in source
assert "The model weights are local files and are intentionally not stored in Git." in source

profiles = (ROOT / "real_world" / "serving" / "profiles.yaml").read_text(encoding="utf-8")
assert "default: laya-uk-tech-v1" in profiles, "the local technical profile must remain the serving default"
assert "auto_load_default: true" in profiles, "the configured default must load on server startup"
assert "auto_task_detection: false" in profiles, "the router setting must remain unchanged"
assert "multilingual:" in profiles, "stock multilingual remains available as manual fallback"

# Load the canonical schema as executable data. Do not copy its labels or text
# into Pascal; the inspector enumerates the JSON object returned by /schema.
schema_path = ROOT / "scripts" / "schema.py"
schema_spec = importlib.util.spec_from_file_location("canonical_laya_schema", schema_path)
assert schema_spec is not None and schema_spec.loader is not None
schema_module = importlib.util.module_from_spec(schema_spec)
schema_spec.loader.exec_module(schema_module)
assert len(schema_module.DOMAIN_LABELS) == 6
assert len(schema_module.FAILURE_LABELS) == 8
questions = schema_module.QUESTIONS
canonical_label_names = [
    label
    for question in questions.values()
    for label in question.get("criteria", {})
]
canonical_descriptions = [
    description
    for question in questions.values()
    for description in question.get("criteria", {}).values()
]

tui = (ROOT / "tui" / "laya-tui.pas").read_text(encoding="utf-8")
status = (ROOT / "tui" / "status.pas").read_text(encoding="utf-8")
schema_view = (ROOT / "tui" / "schema_view.pas").read_text(encoding="utf-8")
all_pascal = tui + "\n" + status + "\n" + schema_view

menu = tui.split("procedure TLayaApp.InitMenuBar;", 1)[1].split(
    "procedure TLayaApp.InitStatusLine;", 1
)[0]
assert "NewSubMenu('o-o ~V~yshnia'" in menu, "Vyshnia menu must remain the leftmost item"
assert menu.index("NewSubMenu('o-o ~V~yshnia'") < menu.index(
    "NewSubMenu('~М~одель'"
) < menu.index("NewSubMenu('~З~апит'"), "the existing menu order must remain"
assert "NewItem('~П~ро Vyshnia Terminal'" in menu, "About Vyshnia Terminal must remain"
assert "Vyshnia Terminal — Laya" in tui

# All health keys are read and rendered; load_error is pinned outside the
# scrollable health list so it remains visible when the list is scrolled.
for key in (
    "device", "max_loaded", "default_profile", "auto_load_default",
    "load_error", "loaded", "registered", "profiles", "auto_task_detection",
    "profile_details",
):
    assert f"'{key}'" in status or f'"{key}"' in status, f"status panel omits health key {key}"
assert "BuildHealthLines" in tui
assert "FHealthList^.NewList" in tui
assert "BuildLoadErrorText(HealthData, FOnline)" in tui
assert "FLoadErrorView^.Text := BuildLoadErrorText" in tui
assert "'!!! ПОМИЛКА ЗАВАНТАЖЕННЯ: '" in status
assert "BuildProfileDetailLines" in tui and "profile_details" in status
for metadata_field in ("source", "role", "description", "enabled"):
    assert f"'{metadata_field}'" in status, f"profile metadata field not displayed: {metadata_field}"

# Schema view must enumerate API objects, never hardcode taxonomy keys/descriptions.
assert "TJSONObject(Questions).Names[I]" in schema_view
assert "TJSONObject(Criteria).Names[J]" in schema_view
assert "JsonText(Question, 'type'" in schema_view
assert "JsonText(Question, 'instructions'" in schema_view
assert "SelectedChoice" in schema_view
assert "ОБРАНО МОДЕЛЛЮ" in schema_view
for label in canonical_label_names:
    assert label not in all_pascal, f"Pascal duplicates canonical schema label: {label}"
for description in canonical_descriptions:
    assert description not in all_pascal, "Pascal duplicates canonical schema description"

# Prediction telemetry is measured in the client around the actual POST.
assert "PredictStartedAt := GetTickCount64;" in tui
assert "Raw := HttpPost('/predict'" in tui
assert "FLastPredictDurationMs := GetTickCount64 - PredictStartedAt;" in tui
assert "FLastPredictBytes := Length(Raw);" in tui
assert "FLastPredictProfile := Profile;" in tui
assert "FLastRawJson := Raw;" in tui
assert "FLastRawJson" in tui and "ShowRawJson" in tui
assert "kbF8, cmLayaRawJson" in tui
assert "kbF9, cmLayaSchema" in tui
assert "kbF10, cmLayaProfileDetails" in tui

# All original keyboard actions stay unchanged. F8-F10 are additive.
for key in (
    "kbF2, cmLayaRefresh",
    "kbF3, cmLayaAsk",
    "kbF4, cmLayaSelect",
    "kbF5, cmLayaLoad",
    "kbF6, cmLayaUnload",
    "kbF7, cmLayaCopy",
    "kbAltX, cmQuit",
):
    assert key in tui, f"existing keyboard action changed or missing: {key}"

assert "Client.IOTimeout := 5000;" in tui
assert "Client.IOTimeout := 1800000;" in tui
for required in (
    "UDrivers", "UViews", "UMenus", "UDialogs", "UApp",
    "TApplication", "PListBox", "PButton", "ExecuteDialog",
    "HttpGet('/health')", "HttpGet('/schema')",
    "HttpPost('/load'", "HttpPost('/unload'", "HttpPost('/predict'",
    "procedure AskModel", "FDefaultProfile", "FStartupLoadError",
    "cmLayaCopy: CopyAnswer",
):
    assert required in tui, f"missing Free Vision TUI/backend contract token: {required}"

backend_test = (ROOT / "scripts" / "test_profile_health_metadata.py").read_text(encoding="utf-8")
assert "SyntheticLoadFailure" in backend_test
assert "fake_common" in backend_test, "backend unit test must not add a PyYAML runtime dependency"

workflow = (ROOT / ".github" / "workflows" / "laya-tui-build.yml").read_text(encoding="utf-8")
assert "fpc-3.3.1.x86_64-linux.tar.gz" in workflow
assert "python scripts/test_profile_health_metadata.py" in workflow
assert "--panels-selftest" in workflow
assert "concurrency:" not in workflow, "every push must retain its own workflow run"

print("Free Vision TUI/backend/schema source contract: PASS")
