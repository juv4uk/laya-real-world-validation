"""Source-contract checks for the complete Free Vision TUI/backend boundary."""
import ast
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
source = (ROOT / "real_world" / "serving" / "serve_profiles.py").read_text(encoding="utf-8")
ast.parse(source)
assert "def _load_questions" in source
assert 'elif self.path == "/schema"' in source
assert 'ap.add_argument("--device"' in source
assert "refusing non-loopback bind" in source

# Laya 0.6.0 exposes Router.loaded and Router.registered as properties.
assert '"loaded": list(self.router.loaded)' in source
assert '"registered": self.router.registered' in source
assert "self.router.loaded()" not in source
assert "self.router.registered()" not in source
assert 'router_cfg.get("auto_load_default", True)' in source
assert 'self.load(default)' in source
for field in (
    "max_loaded", "device", "default_profile", "auto_load_default",
    "load_error", "loaded", "registered", "profiles",
    "profile_details", "auto_task_detection",
):
    assert f'"{field}"' in source, f"/health must expose {field}"
assert "self.profile_details" in source
assert 'spec.get("source")' in source
assert 'spec.get("role")' in source
assert 'spec.get("description")' in source
assert 'spec.get("enabled", True)' in source
assert "self.auto_task_detection" in source
assert '"model.safetensors"' in source
assert "The model weights are local files and are intentionally not stored in Git." in source

profiles = (ROOT / "real_world" / "serving" / "profiles.yaml").read_text(encoding="utf-8")
assert "default: laya-uk-tech-v1" in profiles
assert "auto_load_default: true" in profiles
assert "multilingual:" in profiles
assert "auto_task_detection: false" in profiles

backend_test = ROOT / "scripts" / "test_serve_profiles_health.py"
assert backend_test.is_file(), "model-free backend health metadata test must exist"

tui = (ROOT / "tui" / "laya-tui.pas").read_text(encoding="utf-8")
status = (ROOT / "tui" / "status.pas").read_text(encoding="utf-8")
schema_view = (ROOT / "tui" / "schema_view.pas").read_text(encoding="utf-8")
menu = tui.split("procedure TLayaApp.InitMenuBar;", 1)[1].split(
    "procedure TLayaApp.InitStatusLine;", 1
)[0]
assert "NewSubMenu('o-o ~V~yshnia'" in menu
assert menu.index("NewSubMenu('o-o ~V~yshnia'") < menu.index(
    "NewSubMenu('~М~одель'"
) < menu.index("NewSubMenu('~З~апит'")
assert "NewItem('~П~ро Vyshnia Terminal'" in menu

# Preserve original keyboard assignments and add only F8/F9/F10.
for key in ("kbF2", "kbF3", "kbF4", "kbF5", "kbF6", "kbF7", "kbAltX"):
    assert key in menu, f"existing shortcut {key} must remain available"
for key in ("kbF8", "kbF9", "kbF10"):
    assert key in menu, f"new inspection shortcut {key} must be wired"
assert "cmLayaSchema: ShowSchemaView" in tui or "cmLayaSchema" in tui
assert "cmLayaRaw: ShowRawPrediction" in tui or "cmLayaRaw" in tui
assert "cmLayaStatus: ShowStatusDetails" in tui or "cmLayaStatus" in tui
assert "ShowAbout" in tui and "Vyshnia Terminal — Laya" in tui

http_get = tui.split("function HttpGet(const Path: string): UTF8String;", 1)[1].split(
    "function HttpPost(const Path: string; const Body: UTF8String): UTF8String;", 1
)[0]
http_post = tui.split(
    "function HttpPost(const Path: string; const Body: UTF8String): UTF8String;", 1
)[1].split("function ParseJson", 1)[0]
assert "Client.IOTimeout := 5000;" in http_get
assert "Client.IOTimeout := 1800000;" in http_post
for required in (
    "UDrivers", "UViews", "UMenus", "UDialogs", "UApp", "TApplication",
    "PListBox", "PButton", "ExecuteDialog",
    "HttpGet('/health')", "HttpGet('/schema')",
    "HttpPost('/load'", "HttpPost('/unload'", "HttpPost('/predict'",
    "procedure AskModel", "FDefaultProfile", "FStartupLoadError",
    "автоматично завантажено", "cmLayaCopy: CopyAnswer",
    "GetTickCount64", "Length(Raw)", "FLastRawPrediction",
    "FLastPredictionProfile", "FLastElapsedMs", "FLastResponseBytes",
):
    assert required in tui, f"missing Free Vision TUI/backend contract token: {required}"

load_method = tui.split("procedure TLayaApp.LoadSelectedProfile;", 1)[1].split(
    "procedure TLayaApp.UnloadSelectedProfile;", 1
)[0]
assert "RefreshBackend;" in load_method, "failed /load must refresh /health to expose load_error"

# Every original health value must be available in the permanent/status views.
for field in (
    "max_loaded", "device", "default_profile", "auto_load_default",
    "load_error", "loaded", "registered", "profiles",
    "profile_details", "auto_task_detection",
):
    assert field in status, f"status panel does not read {field}"

# Schema is enumerated from API JSON. No task or label taxonomy is hard-coded.
for required in ("questions", "type", "instructions", "criteria", ">>> [ОБРАНО]", "LastChoice"):
    assert required in schema_view, f"schema view is missing {required}"
questions = runpy.run_path(str(ROOT / "scripts" / "schema.py"))["QUESTIONS"]
assert set(questions) == {"domain", "failure"}
assert len(questions["domain"]["criteria"]) == 6
assert len(questions["failure"]["criteria"]) == 8
assert status.startswith("unit Status;")
assert schema_view.startswith("unit Schema_View;")
assert "procedure AppendWrappedLine" in status.split("implementation", 1)[1]
assert "Status, Schema_View;" in tui
pascal_sources = tui + "\n" + status + "\n" + schema_view
for task in questions.values():
    for label, description in task["criteria"].items():
        assert f"'{label}'" not in pascal_sources, f"duplicated label in Pascal: {label}"
        assert f'"{label}"' not in pascal_sources, f"duplicated label in Pascal: {label}"
        assert description not in pascal_sources, f"duplicated label description in Pascal: {label}"

workflow = (ROOT / ".github" / "workflows" / "laya-tui-build.yml").read_text(encoding="utf-8")
assert "fpc-3.3.1.x86_64-linux.tar.gz" in workflow
assert "fpc-3.3.1.x86_64-win64" in workflow
assert "concurrency:" not in workflow, "independent push runs must not cancel each other"

readme = (ROOT / "tui" / "README.md").read_text(encoding="utf-8")
for key in ("F8", "F9", "F10", "profile_details", "auto_task_detection", "GET /schema", "POST /predict"):
    assert key in readme, f"TUI documentation does not cover {key}"

print("Free Vision TUI/backend source contract: PASS")
