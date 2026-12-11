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

# FPC resolves a unit by NAME. The CI compiles `tui/laya-tui.pas` from the
# repository root, so `uses Foo in 'foo.pas'` would look for ./foo.pas and
# fail. The unit name must therefore equal the filename, and FPC then finds
# it in the source file's own directory.
for _unit_file, _expected in (("status.pas", "Status"),
                              ("schema_view.pas", "Schema_View")):
    _src = (ROOT / "tui" / _unit_file).read_text(encoding="utf-8")
    _decl = _src.split("unit ", 1)[1].split(";", 1)[0].strip()
    assert _decl == _expected, (
        f"{_unit_file} declares unit {_decl!r}, expected {_expected!r}"
    )
    assert _decl in tui, f"{_decl} must appear in the TUI uses clause"
    assert f" in '" not in tui.split("Status")[0][-40:], (
        "unit paths must not be pinned with `in '...'`; they resolve against "
        "the build working directory, not the source directory"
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

# The schema view must match the REAL structure of /schema. This check exists
# because a first version assumed questions.<name> was a map of labels, when
# in fact the labels are the keys of questions.<name>.criteria.
import importlib.util as _ilu

_spec = _ilu.spec_from_file_location("laya_schema", ROOT / "scripts" / "schema.py")
_schema = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(_schema)

assert set(_schema.QUESTIONS) == {"domain", "failure"}, (
    f"/schema must expose domain and failure, got {set(_schema.QUESTIONS)}"
)
for _name, _expected in (("domain", 6), ("failure", 8)):
    _q = _schema.QUESTIONS[_name]
    assert isinstance(_q.get("criteria"), dict), (
        f"questions.{_name}.criteria must be a label->description map"
    )
    assert len(_q["criteria"]) == _expected, (
        f"questions.{_name} must carry {_expected} labels, got {len(_q['criteria'])}"
    )
    assert _q.get("type") and _q.get("instructions"), (
        f"questions.{_name} must carry type and instructions"
    )

# The Pascal side must read criteria as an object, not as a string.
assert "CriteriaOf" in schema_src, "schema_view.pas must resolve criteria explicitly"
assert "jtObject" in schema_src, "criteria is an object; the view must treat it as one"

# The label chosen by the last prediction must be marked, not merely stored.
assert "'> '" in schema_src, (
    "schema_view.pas must mark the selected label so the user can see the choice"
)
assert "SelectedLabel" in schema_src, "the selected label must reach the view"
assert "FLastLabel" in tui, "the TUI must record which label the prediction chose"

# Prediction details: profile, elapsed time and response size.
assert "BuildPredictionLines" in status_src, "prediction details must exist"
assert "BuildPredictionLines(" in tui, "the TUI must call the prediction detail renderer"
assert "GetTickCount64" in tui, "prediction elapsed time must be measured around /predict"
assert "StartTick := GetTickCount64" in tui and "ElapsedMs := GetTickCount64 - StartTick" in tui
assert "Length(Raw)" in tui, "response size must count the exact UTF-8 response bytes"
for part in ("Профіль:", "Час відповіді:", "Розмір:"):
    assert part in status_src, f"prediction details must show {part!r}"

# A raw-JSON action must show the original HTTP response, not the formatted answer.
assert "FLastRawJson := UnicodeString(Raw)" in tui
raw_view = tui.split("procedure TLayaApp.ShowRawJson;", 1)[1].split("procedure TLayaApp.InitMenuBar;", 1)[0]
assert "UTF8Encode(FLastRawJson)" in raw_view and "FResultText" not in raw_view
assert "kbF8, cmLayaRawJson" in tui, "raw JSON must have its own keyboard shortcut"

# load_error must refresh from the authoritative API after a failed manual load.
load_proc = tui.split("procedure TLayaApp.LoadSelectedProfile;", 1)[1].split("procedure TLayaApp.UnloadSelectedProfile;", 1)[0]
assert "RefreshBackend;" in load_proc, "failed load must refresh /health to expose backend load_error"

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
