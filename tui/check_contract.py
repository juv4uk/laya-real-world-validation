"""Source-contract checks for the complete Free Vision TUI/Laya boundary."""
import ast
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVING = (ROOT / "real_world" / "serving" / "serve_profiles.py").read_text(encoding="utf-8")
PROFILES = (ROOT / "real_world" / "serving" / "profiles.yaml").read_text(encoding="utf-8")
MAIN = (ROOT / "tui" / "laya-tui.pas").read_text(encoding="utf-8")
STATUS = (ROOT / "tui" / "status.pas").read_text(encoding="utf-8")
SCHEMA_VIEW = (ROOT / "tui" / "schema_view.pas").read_text(encoding="utf-8")
WORKFLOW = (ROOT / ".github" / "workflows" / "laya-tui-build.yml").read_text(encoding="utf-8")
README = (ROOT / "tui" / "README.md").read_text(encoding="utf-8")
HEALTH_TEST = (ROOT / "scripts" / "test_profile_health_metadata.py").read_text(encoding="utf-8")

ast.parse(SERVING)

# Preserve the existing API and router boundary.
for required in (
    "def _load_questions",
    'elif self.path == "/schema"',
    'ap.add_argument("--device"',
    "refusing non-loopback bind",
    '"loaded": list(self.router.loaded)',
    '"registered": self.router.registered',
    'router_cfg.get("auto_load_default", True)',
    "self.load(default)",
    '"default_profile": self.default_profile',
    '"load_error": self.load_error',
    '"model.safetensors"',
):
    assert required in SERVING, f"backend boundary token missing: {required}"
assert "self.router.loaded()" not in SERVING
assert "self.router.registered()" not in SERVING

# Health metadata is additive and copied from the existing YAML, including
# disabled profiles. Router/inference behavior and scripts/schema.py stay put.
for required in (
    "def _profile_details",
    "def _auto_task_detection",
    "return router.get(\"auto_task_detection\", False)",
    '"profile_details": self.profile_details',
    '"auto_task_detection": self.auto_task_detection',
    '("source", "role", "description", "enabled")',
):
    assert required in SERVING, f"health metadata contract missing: {required}"
assert "laya-uk-tech-v1-seed43" in PROFILES and "enabled: false" in PROFILES
for required in (
    "test_profile_metadata_is_copied_verbatim_for_every_configured_profile",
    "test_metadata_does_not_invent_missing_values",
    "test_auto_task_detection_is_reported_from_router_config",
    "test_health_adds_metadata_without_changing_existing_fields",
    "laya-uk-tech-v1-seed43",
):
    assert required in HEALTH_TEST, f"backend metadata regression test missing: {required}"

# The status unit owns /health formatting and the complete scrollable detail view.
assert STATUS.startswith("unit Status;"), "tui/status.pas must be the Status unit"
for field in (
    "max_loaded", "device", "default_profile", "auto_load_default",
    "load_error", "loaded", "registered", "profiles", "auto_task_detection",
    "profile_details", "source", "role", "description", "enabled",
):
    assert f"'{field}'" in STATUS, f"status view does not expose {field}"
assert "procedure PopulateHealthPanel" in STATUS
assert "procedure ShowHealthDetails" in STATUS
health_panel = STATUS.split("procedure PopulateHealthPanel", 1)[1].split(
    "procedure AddArrayLines", 1
)[0]
assert "!!! load_error:" in health_panel, "non-empty load_error must remain visibly emphasized"
assert health_panel.index("!!! load_error:") < health_panel.index("'device: '"), (
    "load_error must stay at the top of the scrollable status panel"
)

# The schema unit is data-driven: it reads all question/type/instructions/
# criteria entries and never owns taxonomy strings.
assert SCHEMA_VIEW.startswith("unit Schema_View;")
for required in ("procedure ShowSchemaView", "'type'", "'instructions'", "'criteria'", "'[>] '", "'[ ] '"):
    assert required in SCHEMA_VIEW, f"schema viewer feature missing: {required}"

# No label names/descriptions are duplicated in any Pascal source.
spec = importlib.util.spec_from_file_location(
    "schema_labels", ROOT / "scripts" / "schema.py"
)
schema_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(schema_module)
all_labels = list(schema_module.DOMAIN_LABELS) + list(schema_module.FAILURE_LABELS)
pascal_sources = "\\n".join(
    path.read_text(encoding="utf-8") for path in sorted((ROOT / "tui").glob("*.pas"))
)
leaked = [label for label in all_labels if label in pascal_sources]
assert not leaked, f"label text duplicated in Pascal sources: {leaked}"
assert len(schema_module.DOMAIN_LABELS) == 6, "domain must have 6 labels"
assert len(schema_module.FAILURE_LABELS) == 8, "failure must have 8 labels"

# Main TUI integrates the modules and keeps its previous menus and hotkeys.
menu = MAIN.split("procedure TLayaApp.InitMenuBar;", 1)[1].split(
    "procedure TLayaApp.InitStatusLine;", 1
)[0]
assert "Status, Schema_View" in MAIN
assert "FInfoView: PListBox" in MAIN
assert "PopulateHealthPanel(FInfoView, HealthData, FLastStatus, FInfoWrapWidth)" in MAIN
assert "ShowHealthDetails(HealthData, FSelectedProfile)" in MAIN
assert "New(PListBox, Init(R, 1, HealthScroll))" in MAIN
assert "ShowSchemaView(Questions, FChosenDomain, FChosenFailure)" in MAIN
assert "HttpGet('/health')" in MAIN and "HttpGet('/schema')" in MAIN
assert "cmLayaHealth: ShowHealth" in MAIN
assert "cmLayaSchema: ShowSchema" in MAIN
assert "cmLayaRawJson: ShowRawJson" in MAIN
assert "kbF10, cmLayaHealth" in menu
assert "kbF9, cmLayaSchema" in menu
assert "kbF8, cmLayaRawJson" in menu
assert "NewItem('~П~ро Vyshnia Terminal'" in menu
assert "NewItem('~В~ихід', '', kbAltX" in menu
for hotkey in ("kbF2", "kbF3", "kbF4", "kbF5", "kbF6", "kbF7", "kbAltX"):
    assert hotkey in menu, f"existing hotkey was removed: {hotkey}"
assert "Vyshnia Terminal — Laya" in MAIN

# Predict timing encloses HttpPost only; byte count is UTF-8 response bytes.
ask = MAIN.split("procedure TLayaApp.AskModel;", 1)[1].split(
    "procedure TLayaApp.ShowHealth;", 1
)[0]
assert ask.index("T0 := GetTickCount64;") < ask.index("HttpPost('/predict'") < ask.index(
    "FLastPredictMs := Int64(GetTickCount64 - T0);"
)
for required in (
    "FLastPredictProfile := Profile",
    "FLastPredictBytes := Length(Raw)",
    "FRawJson := UnicodeString(Raw)",
    "FChosenDomain :=",
    "FChosenFailure :=",
    "'Час: '",
    "'Розмір відповіді: '",
    "'Профіль: ' + FLastPredictProfile",
):
    assert required in ask, f"prediction detail missing: {required}"
assert "procedure TLayaApp.ShowRawJson" in MAIN
assert "cmLayaRawJson" in MAIN

# Build/test workflow is explicit, bounded, and does not cancel prior pushes.
assert "fpc-3.3.1.x86_64-linux.tar.gz" in WORKFLOW
assert "PyYAML" not in WORKFLOW, "the metadata contract test must stay dependency-free"
assert "sys.modules.setdefault" in HEALTH_TEST
assert "scripts/test_profile_health_metadata.py" in WORKFLOW
assert "concurrency:" not in WORKFLOW, "push runs must not cancel/replace one another"

# README must map panels back to their actual API/data source.
for required in (
    "GET /health",
    "GET /schema",
    "profile_details",
    "auto_task_detection",
    "load_error",
    "F8",
    "F9",
    "F10",
    "scripts/schema.py",
    "tui/status.pas",
    "tui/schema_view.pas",
):
    assert required in README, f"README missing panel/source documentation: {required}"

print("Free Vision TUI/backend completeness contract: PASS")
