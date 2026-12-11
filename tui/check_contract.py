"""Source-contract checks for the Free Vision TUI/backend boundary."""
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
assert "def _profile_details" in source
assert "def _auto_task_detection" in source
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
assert "kbF2" in menu and "kbF3" in menu and "kbF4" in menu
assert "kbF5" in menu and "kbF6" in menu and "kbF7" in menu
assert "kbF8" in menu and "kbF9" in menu and "kbF12" in menu
assert "kbF10" not in menu, "F10 must remain available for standard menu activation"
assert "kbAltX" in menu
assert "cmLayaStatus: ShowStatusDetails" in tui
assert "cmLayaSchema: ShowSchemaDetails" in tui
assert "cmLayaRawJson: ShowRawJson" in tui
assert "FLastPredictMs" in tui and "FLastResponseBytes" in tui
assert "GetTickCount64" in tui
assert "FLastRawJson := Raw" in tui
assert "F12 — сирий JSON" in tui
assert "!!! ПОМИЛКА АВТОЗАВАНТАЖЕННЯ:" in tui
assert "Status, Schema_View" in tui
assert "BuildStatusLines(Data)" in tui
assert "BuildSchemaLines(Data, FLastDomainChoice, FLastFailureChoice)" in tui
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

# The schema renderer must be data-driven: no canonical label keys or descriptions
# may be embedded in Pascal source. The schema.py module remains the authority.
questions = runpy.run_path(str(ROOT / "scripts" / "schema.py"))["QUESTIONS"]
assert len(questions["domain"]["criteria"]) == 6
assert len(questions["failure"]["criteria"]) == 8
status_view = (ROOT / "tui" / "status.pas").read_text(encoding="utf-8")
schema_view = (ROOT / "tui" / "schema_view.pas").read_text(encoding="utf-8")
production_pascal = tui + status_view + schema_view
for task in questions.values():
    for label, description in task["criteria"].items():
        assert label not in production_pascal, f"canonical label duplicated in Pascal: {label}"
        assert description not in production_pascal, f"canonical description duplicated in Pascal: {label}"
assert "BuildStatusLines" in status_view and "load_error" in status_view
assert "profile_details" in status_view and "auto_task_detection" in status_view
assert "NOT_VERIFIED" in status_view
assert "BuildSchemaLines" in schema_view and "criteria" in schema_view
assert "Instructions" in schema_view and "[ОБРАНО]" in schema_view

profile_test = ROOT / "scripts" / "test_profile_health.py"
assert profile_test.is_file(), "backend /health metadata tests must exist"
pascal_view_test = ROOT / "tui" / "test_status_views.pas"
assert pascal_view_test.is_file(), "synthetic load_error and schema rendering tests must exist"
assert "synthetic-load-failure" in pascal_view_test.read_text(encoding="utf-8")
load_section = tui.split("procedure TLayaApp.LoadSelectedProfile;", 1)[1].split(
    "procedure TLayaApp.UnloadSelectedProfile;", 1
)[0]
assert "RefreshBackend;" in load_section, "a failed POST /load must refresh /health load_error"

workflow = (ROOT / ".github" / "workflows" / "laya-tui-build.yml").read_text(encoding="utf-8")
assert "fpc-3.3.1.x86_64-linux.tar.gz" in workflow, "CI must install the FPC 3.3.1 Unicode Free Vision toolchain"

print("Free Vision TUI/backend source contract: PASS")
