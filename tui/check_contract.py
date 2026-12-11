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

workflow = (ROOT / ".github" / "workflows" / "laya-tui-build.yml").read_text(encoding="utf-8")
assert "fpc-3.3.1.x86_64-linux.tar.gz" in workflow, "CI must install the FPC 3.3.1 Unicode Free Vision toolchain"

print("Free Vision TUI/backend source contract: PASS")


# --- /health completeness ---------------------------------------------------
# Every field the backend already returns must be surfaced. The panel is the
# single place that decides what the user sees, so the assertions live there.
update_info = tui.split("procedure TLayaApp.UpdateInfo;", 1)[1].split(
    "procedure TLayaApp.UpdateQueryView;", 1
)[0]
for field, token in [
    ("device", "FDevice"),
    ("max_loaded", "FMaxLoaded"),
    ("default_profile", "FDefaultProfile"),
    ("auto_load_default", "FAutoLoadDefault"),
    ("registered", "FRegistered"),
    ("loaded", "FLoaded"),
    ("load_error", "FStartupLoadError"),
    ("auto_task_detection", "FAutoTaskDetection"),
]:
    assert token in update_info, f"/health field {field} is not rendered in the panel"

# load_error must be rendered by the panel itself, not only carried in the
# transient status line that the next action overwrites.
assert "ПОМИЛКА" in update_info, "load_error needs a permanent, visible marker"

# --- schema comes from /schema only ----------------------------------------
schema_proc = tui.split("procedure TLayaApp.ShowSchema;", 1)[1].split(
    "procedure TLayaApp.ShowRawJson;", 1
)[0]
assert "HttpGet('/schema')" in schema_proc, "the schema view must read /schema"
assert "criteria" in schema_proc, "the schema view must render label criteria"
assert "FChosenDomain" in schema_proc and "FChosenFailure" in schema_proc, (
    "the schema view must highlight the labels the model chose"
)

# Criterion 4: no label text may be duplicated in Pascal. The canonical labels
# live in scripts/schema.py and reach the UI through /schema.
import importlib.util

spec = importlib.util.spec_from_file_location("schema_labels", ROOT / "scripts" / "schema.py")
schema_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(schema_module)
all_labels = list(schema_module.DOMAIN_LABELS) + list(schema_module.FAILURE_LABELS)
leaked = [label for label in all_labels if label in tui]
assert not leaked, f"label text duplicated in the TUI source: {leaked}"
assert len(schema_module.DOMAIN_LABELS) == 6, "domain must have 6 labels"
assert len(schema_module.FAILURE_LABELS) == 8, "failure must have 8 labels"

# --- prediction details -----------------------------------------------------
ask = tui.split("procedure TLayaApp.AskModel;", 1)[1].split(
    "procedure TLayaApp.ShowAbout;", 1
)[0]
assert "GetTickCount64" in ask, "the prediction must be timed"
assert "Length(Raw)" in ask, "the response size must be measured"
assert "FLastPredictProfile" in ask, "the answering profile must be recorded"
assert "FRawJson" in ask, "the raw response must be kept for inspection"
for token in ("FLastPredictMs", "FLastPredictBytes"):
    assert token in update_info, f"{token} is measured but never shown"

# --- raw JSON reachable -----------------------------------------------------
assert "cmLayaRawJson" in menu, "the raw JSON must be reachable from the menu"
assert "cmLayaSchema" in menu, "the schema view must be reachable from the menu"
assert "procedure TLayaApp.ShowRawJson;" in tui, "ShowRawJson must exist"

# --- backend contract -------------------------------------------------------
serving = (ROOT / "real_world" / "serving" / "serve_profiles.py").read_text(encoding="utf-8")
for field in ("profile_details", "auto_task_detection", "server_version"):
    assert f'"{field}"' in serving, f"/health must expose {field}"
assert "PROFILE_DETAIL_FIELDS" in serving, "profile metadata keys must be declared once"
for key in ("role", "description", "enabled", "source"):
    assert f'"{key}"' in serving, f"profile_details must carry {key}"

# The existing hotkeys must survive this change.
for hotkey in ("kbF2", "kbF3", "kbF4", "kbF5", "kbF6", "kbF7", "kbAltX"):
    assert hotkey in tui, f"hotkey {hotkey} disappeared"


# --- the status panel must not clip ----------------------------------------
# The panel occupies a five-row band (y=3..8). UpdateInfo emits more lines than
# that, so it must be a scrollable list; a PStaticText would silently hide the
# extra fields, which is exactly the bug this task exists to fix.
assert "FInfoView: PListBox;" in tui, (
    "the status panel must be a PListBox: a static text clips the extra fields"
)
assert "FInfoView: PStaticText;" not in tui, (
    "the status panel must not be static text"
)
assert "FInfoView^.NewList(" in update_info, "the panel must be refilled as a list"

import re

panel_match = re.search(r"R\.Assign\(30, 3, ContentRight - 1, (\d+)\)", tui)
assert panel_match, "the status panel rectangle must be discoverable"
panel_rows = int(panel_match.group(1)) - 3
emitted = len(re.findall(r"S := S \+ ", update_info)) + 1
assert emitted > panel_rows, (
    f"the panel emits {emitted} lines into {panel_rows} rows — it must stay scrollable"
)


# --- helper declaration order ----------------------------------------------
# Pascal needs a routine declared before it is called. Standalone helpers are
# easy to add below their first caller, which fails to compile rather than
# failing a test, so guard the two that the panels rely on.
for helper, first_caller in [
    ("procedure SplitLines(", "procedure TLayaApp.UpdateInfo;"),
    ("procedure WrapInto(", "procedure TLayaApp.ShowSchema;"),
]:
    assert helper in tui, f"{helper} must exist"
    assert tui.index(helper) < tui.index(first_caller), (
        f"{helper} is declared after {first_caller}; Pascal needs it declared first"
    )


# --- diagnostics window -----------------------------------------------------
diag = tui.split("procedure TLayaApp.ShowDiagnostics;", 1)[1].split(
    "procedure TLayaApp.ShowAbout;", 1
)[0]
for token, what in [
    ("FServerVersion", "backend version"),
    ("FRequestCount", "request count"),
    ("FFailureCount", "failure count"),
    ("FLastPredictMs", "last response time"),
    ("FConfigPath", "profiles.yaml path"),
]:
    assert token in diag, f"diagnostics must show {what}"
assert "cmLayaDiagnostics" in menu, "diagnostics must be reachable from the menu"
assert "New(PDialog," in diag, "diagnostics must be a real window"
