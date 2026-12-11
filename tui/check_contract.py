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

workflow = (ROOT / ".github" / "workflows" / "laya-tui-build.yml").read_text(encoding="utf-8")
assert "fpc-3.3.1.x86_64-linux.tar.gz" in workflow, "CI must install the FPC 3.3.1 Unicode Free Vision toolchain"
assert '-Fu./tui' in workflow, "Linux CI must search the directory containing owned TUI units"

print("Free Vision TUI/backend source contract: PASS")


# --- Complete model visibility contract -----------------------------------
server = (ROOT / "real_world" / "serving" / "serve_profiles.py").read_text(encoding="utf-8")
status = (ROOT / "tui" / "status.pas").read_text(encoding="utf-8")
schema_view = (ROOT / "tui" / "schema_view.pas").read_text(encoding="utf-8")
backend_test = (ROOT / "scripts" / "test_serve_profiles_health.py").read_text(encoding="utf-8")

for field in (
    "max_loaded", "device", "default_profile", "auto_load_default", "load_error",
    "loaded", "registered", "profiles", "profile_details", "auto_task_detection",
):
    assert f'"{field}"' in server or f"'{field}'" in status, f"missing health field: {field}"

for metadata in ("source", "role", "description", "enabled"):
    assert f'"{metadata}"' in server, f"profile_details is missing {metadata}"

assert '"profile_details": self.profile_details' in server
assert '"auto_task_detection": self.auto_task_detection' in server
assert "key in spec" in server, "profile_details must copy only metadata keys present in YAML"
assert 'bool(spec.get("enabled", True))' not in server, "profile_details must not fabricate absent enabled values"
assert "NOT_VERIFIED" in status, "missing API values must be marked, not defaulted"
assert "FHealthJson := HttpGet('/health')" in tui
assert "BuildHealthRows(HealthData" in tui
assert "!!! load_error:" in status, "load_error must remain first and visible in the persistent status list"
assert "profile_details" in status and "description" in status and "enabled" in status

assert "HttpGet('/schema')" in tui
assert "CreateSchemaDialog" in tui
assert "criteria" in schema_view and "instructions" in schema_view and "type" in schema_view
assert "[ВИБІР]" in schema_view
# Read the canonical schema as data; never copy its labels/descriptions into Pascal.
questions = runpy.run_path(str(ROOT / "scripts" / "schema.py"))["QUESTIONS"]
assert len(questions["domain"]["criteria"]) == 6, "domain must contain six canonical criteria"
assert len(questions["failure"]["criteria"]) == 8, "failure must contain eight canonical criteria"
pascal_units = sorted((ROOT / "tui").glob("*.pas"))
for unit_path in pascal_units:
    unit_source = unit_path.read_text(encoding="utf-8")
    for task_name, task in questions.items():
        for label, description in task["criteria"].items():
            assert label not in unit_source, (
                f"{unit_path.name}: schema label {label!r} from {task_name} "
                "must come only from GET /schema"
            )
            assert description not in unit_source, (
                f"{unit_path.name}: schema description for {label!r} from {task_name} "
                "must come only from GET /schema"
            )
    # The current UI uses text markers only, so it does not depend on block glyphs.
    assert not any(chr(0x2580) <= char <= chr(0x259F) for char in unit_source), (
        f"{unit_path.name}: use text/ASCII markers rather than block glyphs"
    )

assert "GetTickCount64" in tui
assert "FLastAnswerMillis := GetTickCount64 - PredictStarted" in tui
assert "FLastAnswerBytes := Length(Raw)" in tui
assert "FLastAnswerJson := Raw" in tui
assert "FLastAnswerProfile := Profile" in tui
assert "cmLayaJson" in tui and "kbF8" in tui and "ShowLastJson" in tui
assert "FLastDomainChoice" in tui and "FLastFailureChoice" in tui

prediction = tui.split("procedure TLayaApp.AskModel;", 1)[1].split(
    "procedure TLayaApp.ShowAbout;", 1
)[0]
for visible_detail in ("Профіль:", "Час POST /predict:", "Розмір відповіді:", "Маршрут:"):
    assert visible_detail in prediction, f"prediction result must display {visible_detail!r}"

load_section = tui.split("procedure TLayaApp.LoadSelectedProfile;", 1)[1].split(
    "procedure TLayaApp.UnloadSelectedProfile;", 1
)[0]
load_error_path = load_section.split("except", 1)[1]
assert "RefreshBackend;" in load_error_path, "failed /load must refresh /health and surface load_error"

# No existing menu/key command is replaced or removed.
for unchanged in (
    "kbF2, cmLayaRefresh", "kbF3, cmLayaAsk", "kbF4, cmLayaSelect",
    "kbF5, cmLayaLoad", "kbF6, cmLayaUnload", "kbF7, cmLayaCopy",
    "kbAltX, cmQuit",
):
    assert unchanged in menu, f"existing key binding changed: {unchanged}"
assert "NewItem('~П~ро Vyshnia Terminal'" in menu
assert "NewSubMenu('~М~одель'" in menu and "NewSubMenu('~З~апит'" in menu

assert "auto_task_detection" in backend_test
assert "profile_details" in backend_test
assert "scripts/schema.py" not in backend_test or "QUESTIONS" not in backend_test

print("Laya full-visibility contract: PASS")
