"""Source-contract checks for the Free Vision TUI/backend boundary."""
import ast
import importlib.util
import subprocess
import sys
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

# Additional API/TUI completeness contract.
assert '"profile_details"' in source
assert '"auto_task_detection"' in source
assert 'self.auto_task_detection = bool(router_cfg.get("auto_task_detection", False))' in source
assert 'auto_task_detection=self.auto_task_detection' in source

status_unit = (ROOT / "tui" / "status.pas").read_text(encoding="utf-8")
schema_unit = (ROOT / "tui" / "schema_view.pas").read_text(encoding="utf-8")
assert "!!! load_error:" in status_unit, "non-empty load_error must be conspicuous in the permanent panel"
assert "load_error: —" in status_unit, "empty load_error must still be explicit"
assert "profile_details" in status_unit and "auto_task_detection" in status_unit
assert "TJSONObject(Questions).Count" in schema_unit
assert "TJSONObject(Criteria).Count" in schema_unit
assert "TJSONObject(Criteria).Names[J]" in schema_unit
assert ">> [ОБРАНО]" in schema_unit

# Verify the current canonical taxonomy is exactly 6 domain + 8 failure entries.
schema_spec = importlib.util.spec_from_file_location(
    "laya_canonical_schema_for_contract", ROOT / "scripts" / "schema.py"
)
assert schema_spec is not None and schema_spec.loader is not None
schema_module = importlib.util.module_from_spec(schema_spec)
schema_spec.loader.exec_module(schema_module)
assert len(schema_module.QUESTIONS["domain"]["criteria"]) == 6
assert len(schema_module.QUESTIONS["failure"]["criteria"]) == 8
pascal_sources = "\\n".join([
    (ROOT / "tui" / "laya-tui.pas").read_text(encoding="utf-8"),
    status_unit,
    schema_unit,
])
for question in schema_module.QUESTIONS.values():
    for label, description in question.get("criteria", {}).items():
        assert label not in pascal_sources, f"taxonomy label duplicated in Pascal: {label}"
        assert description not in pascal_sources, f"taxonomy description duplicated in Pascal: {label}"

# The backend regression test includes an injected load failure and checks /health.load_error.
backend_test = subprocess.run(
    [sys.executable, str(ROOT / "scripts" / "test_profile_health_metadata.py")],
    cwd=ROOT, text=True, capture_output=True, check=False,
)
if backend_test.returncode != 0:
    raise AssertionError(
        "backend profile health tests failed:\\n" + backend_test.stdout + backend_test.stderr
    )
print(backend_test.stdout.strip())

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
    "FormatHealthPanel",
    "FormatHealthDetails",
    "FormatSchemaView",
    "ShowRawPrediction",
    "GetTickCount64",
    "FLastRawJSON",
    "FLastResponseBytes",
    "kbF8",
    "kbF9",
    "kbF10",
    "FDefaultProfile",
    "FStartupLoadError",
    "автоматично завантажено",
    "cmLayaCopy: CopyAnswer",
):
    assert required in tui, f"missing Free Vision TUI/backend contract token: {required}"

workflow = (ROOT / ".github" / "workflows" / "laya-tui-build.yml").read_text(encoding="utf-8")
assert "fpc-3.3.1.x86_64-linux.tar.gz" in workflow, "CI must install the FPC 3.3.1 Unicode Free Vision toolchain"

print("Free Vision TUI/backend source contract: PASS")
