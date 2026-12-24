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
# The brand menu is built from the BrandMark constant, so the source no longer
# spells the mark inline. Assert the wiring here and the mark itself below.
assert "NewSubMenu(BrandMark," in menu, (
    "Vyshnia must be the leftmost brand menu, built from BrandMark alone"
)
assert "~V~yshnia" not in menu, (
    "the brand menu carries the mark alone, without a side label"
)
assert menu.index("NewSubMenu(BrandMark,") < menu.index(
    "NewSubMenu('~М~одель'"
) < menu.index("NewSubMenu('~З~апит'"), "brand menu must precede application menus"
assert "NewItem('~П~ро Vyshnia Terminal'" in menu

# --- Brand mark -------------------------------------------------------------
import re

mark_match = re.search(r"BRAND_MARK\s*=\s*'([^']*)'", tui)
assert mark_match, "BRAND_MARK must be declared"
MARK = mark_match.group(1)

# The mark is the cherry on the cake: brackets read as the cake surface and the
# `o` as the cherry sitting on it.
assert MARK == "(o)", f"unexpected brand mark {MARK!r}"
assert len(MARK) == 3, "the brand mark must stay three cells wide"
assert MARK[0] == "(" and MARK[2] == ")", "the cake surface must bracket the cherry"
assert MARK[1] == "o", "the cherry must be the `o` between the brackets"

# Pure ASCII is the whole point: it removes the tofu-box risk entirely, so no
# separate text fallback path is needed for the primary mark.
assert MARK.isascii(), "the brand mark must be pure ASCII"
assert MARK.isprintable(), "the brand mark must be printable"

# The previous mark stays reachable for comparison and rollback.
assert "BRAND_MARK_LEGACY" in tui, "the previous mark must stay available"
assert "'--legacy-logo'" in tui, "--legacy-logo must exist"
assert "BrandMark := BRAND_MARK_LEGACY" in tui, "the legacy mark must actually be applied"
assert "BrandMark := BRAND_MARK;" in tui, "the brand mark must be the default"

# --- About window -----------------------------------------------------------
# The full drawing lives in the About dialog, not in the menu bar, because the
# menu bar is one row tall. It must stay pure ASCII for the same reason the
# mark does: no font may turn it into tofu.
art_match = re.search(r"ABOUT_ART\s*=\s*(.+?);\n", tui, re.S)
assert art_match, "ABOUT_ART must be declared"
ART = art_match.group(1)
assert ART.isascii(), "the About drawing must be pure ASCII"

art_rows = re.findall(r"'((?:[^']|'')*)'", ART)
assert len(art_rows) >= 8, f"the About drawing must be at least 8 rows, got {len(art_rows)}"
unpacked = [row.replace("''", "'") for row in art_rows]
assert all(len(row) <= 31 for row in unpacked), "the About drawing must fit the dialog width"
assert any("`---'" in row for row in unpacked), "the drawing must show the cherry"
assert any("|====" in row for row in unpacked), "the drawing must show the cake"

about = tui.split("procedure TLayaApp.ShowAbout;", 1)[1].split(
    "procedure TLayaApp.HandleEvent", 1
)[0]
assert "New(PDialog," in about, "About must open a real dialog window"
assert "UnicodeString(ABOUT_ART)" in about, "the dialog must render the drawing"
assert "ExecView(Dialog)" in about, "the dialog must be shown modally"
assert "Dispose(Dialog, Done)" in about, "the dialog must be freed"
# The About entry must remain reachable from the brand menu.
assert "cmLayaAbout" in menu, "the About entry must stay in the brand menu"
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


# --- Повнота TUI: усе, що бекенд віддає, мусить бути видимим ---------------
# Джерело істини — /health і /schema. Якщо поле є в API і його немає в TUI,
# користувач не бачить стану власної моделі.

health_src = (ROOT / "real_world" / "serving" / "serve_profiles.py").read_text(encoding="utf-8")
status_src = (ROOT / "tui" / "status.pas").read_text(encoding="utf-8")
schema_src = (ROOT / "tui" / "schema_view.pas").read_text(encoding="utf-8")

# 1. Бекенд віддає метадані профілів і auto_task_detection.
for field in ("profile_details", "auto_task_detection"):
    assert f'"{field}"' in health_src, f"/health must expose {field}"
for key in ('"role"', '"description"', '"enabled"', '"source"'):
    assert key in health_src, f"profile_details must carry {key}"
assert '"enabled": spec.get("enabled")' in health_src, (
    "profile_details must preserve the YAML enabled value"
)
assert 'bool(spec.get("enabled", True))' not in health_src, (
    "profile_details must not infer enabled=true when the YAML key is absent"
)
assert "test_missing_enabled_metadata_is_not_invented" in (
    ROOT / "scripts" / "test_health_details.py"
).read_text(encoding="utf-8")

# 2. Кожне з 8 полів /health видно в TUI — або в панелі стану, або в списках.
#    profiles і loaded уже мають окремі віджети, тому шукаємо по обох файлах.
_shown_anywhere = status_src + tui
for field in ("max_loaded", "device", "default_profile", "auto_load_default",
              "load_error", "loaded", "registered", "profiles"):
    assert f"'{field}'" in _shown_anywhere, (
        f"/health field {field} is fetched but never displayed"
    )
# Ті, що раніше губилися, мусять бути саме в панелі стану.
for field in ("max_loaded", "auto_load_default", "registered"):
    assert f"'{field}'" in status_src, (
        f"/health field {field} must appear in the status panel"
    )

# 3. load_error має окремий видимий рядок, а не лише рядок стану.
assert "HealthHasError" in status_src, "load_error needs a dedicated visible marker"
assert "Помилка" in status_src, "the error row must have its own caption"

# 4. Схема показує мітки й тип, і бере їх лише з /schema.
#    Мітки лежать у ОБ'ЄКТІ criteria (ключ = мітка, значення = опис),
#    а не в масиві labels/options/choices. Перевіряємо саме це.
for token in ("criteria", "type", "instructions"):
    assert token in schema_src, f"the schema view must read {token} from /schema"
for wrong in ("'labels'", "'options'", "'choices'"):
    assert wrong not in schema_src, (
        f"schema_view.pas reads {wrong}, but scripts/schema.py has no such field"
    )

# 4b. Кількість міток мусить збігатися з джерелом істини: 6 domain, 8 failure.
import re as _re3

schema_py = (ROOT / "scripts" / "schema.py").read_text(encoding="utf-8")

for _question, _expected in (("domain", 6), ("failure", 8)):
    _block = _re3.search(
        rf"{_question.upper()}_LABELS = \[(.*?)\]", schema_py, _re3.S
    )
    assert _block is not None, f"{_question} labels not found in scripts/schema.py"
    _found = len(_re3.findall(r'"[a-z_]+"', _block.group(1)))
    assert _found == _expected, (
        f"{_question} must have {_expected} labels, scripts/schema.py has {_found}"
    )

# 5. Жодного задубльованого підпису мітки в Pascal.
#    Підписи міток живуть у scripts/schema.py; якщо вони з'явились у .pas —
#    джерело істини роздвоїлось.
import re as _re2

_label_names = set()
for _match in _re2.finditer(r'^\s{4,}([a-z][a-z0-9_]{3,}):\s*\{', schema_py, _re2.M):
    _label_names.add(_match.group(1))
for _name in sorted(_label_names):
    for _pas in (ROOT / "tui").glob("*.pas"):
        _text = _pas.read_text(encoding="utf-8")
        assert f"'{_name}'" not in _text, (
            f"label {_name!r} is hard-coded in {_pas.name}; "
            "labels must come from /schema only"
        )

# 6. Деталі прогнозу: профіль, час, розмір.
for token in ("FLastProfile", "FLastElapsedMs", "FLastResponseBytes"):
    assert token in tui, f"prediction details must include {token}"
assert "GetTickCount64" in tui, "prediction duration must be measured in the TUI"

# 7. Панелі справді підключені, а не лежать окремими файлами.
assert "status, schema_view" in tui, "both units must be in the uses clause"
assert "HealthPanel(Data)" in tui, "the status panel must be built from /health"
assert "SchemaPanel(Data" in tui, "the schema panel must be built from /schema"

# 8. Нові можливості не зламали наявні команди.
for cmd in ("cmLayaRefresh", "cmLayaSelect", "cmLayaLoad", "cmLayaUnload",
            "cmLayaAsk", "cmLayaCopy", "cmLayaAbout"):
    assert cmd in tui, f"{cmd} must remain wired"

# 9. Діагностика: версія, лічильники, шлях до конфігурації.
for field in ("server_version", "requests_total", "requests_failed",
              "last_response_ms", "config_path"):
    assert f'"{field}"' in health_src, f"/health must expose diagnostics field {field}"
    assert f"'{field}'" in status_src, f"the diagnostics panel must show {field}"
assert "DiagnosticsPanel" in tui, "the diagnostics panel must be wired into the TUI"

# 10. Відкат на ASCII: панелі не сміють мати власних не-ASCII гліфів поза
#     єдиним перемикачем AsciiOnly.
for unit_name, unit_src in (("status.pas", status_src), ("schema_view.pas", schema_src)):
    assert "AsciiOnly" in unit_src, f"{unit_name} must honour the ASCII fallback"
assert "status.AsciiOnly" in tui and "schema_view.AsciiOnly" in tui, (
    "one flag must switch every panel, not just the brand mark"
)

# 11. The complete details are reachable from real menu shortcuts and scroll.
for key in ("kbF8", "kbF9", "kbF12"):
    assert key in menu, f"{key} must open a full inspection view"
for command in ("cmLayaSchema", "cmLayaRawJson", "cmLayaStatus"):
    assert command in tui, f"{command} must be wired to a command handler"
assert "kbF10" not in menu, "F10 remains available for Free Vision menu activation"
assert "ShowLinesDialog" in tui and "New(PScrollBar" in tui and "New(PListBox" in tui, (
    "schema, status and raw JSON viewers must be scrollable"
)

# 12. Every profile metadata field, including source, must be rendered.
assert "ApiFieldText(Entry, 'source')" in status_src, "profile source is not displayed"
assert "ApiFieldText(Entry, 'role')" in status_src
assert "ApiFieldText(Entry, 'description')" in status_src
assert "ApiFieldText" in status_src, "missing API fields must be rendered as NOT_VERIFIED"
assert "EnabledValue.JSONType <> jtBoolean" in status_src
assert "[NOT_VERIFIED]" in status_src and "enabled: NOT_VERIFIED" in status_src

# 13. The last prediction marks both task labels, not only domain.
assert "FLastFailureLabel" in tui
assert "FLastDomainLabel := JsonText(FindData(Answers, 'domain'), 'choice', '')" in tui
assert "FLastFailureLabel := JsonText(FindData(Answers, 'failure'), 'choice', '')" in tui
assert "SchemaPanel(Data, FLastDomainLabel, FLastFailureLabel)" in tui
assert "FLastDomainLabel := JsonText(FindData(Answers, 'domain'), 'choice', '')" in tui
assert "FLastFailureLabel := JsonText(FindData(Answers, 'failure'), 'choice', '')" in tui

# 14. load_error is pinned to the main view until /health clears it.
assert "if FHealthHasError then" in tui and "FLoadError" in tui
assert "!!! ПОМИЛКА ЗАВАНТАЖЕННЯ" in tui

# 15. load_error has its own visible red/inverse Free Vision palette row.
assert "TErrorStaticText = object(TStaticText)" in tui
assert "function TErrorStaticText.GetPalette: PPalette" in tui
assert "ErrorPalette: String[1] = #79" in tui
assert "FErrorView^.Show" in tui and "FErrorView^.Hide" in tui

# 16. Backend really retains all YAML profile specs and tracks response time.
assert "self.profile_specs = profiles" in health_src
assert "def record_http_response" in health_src
assert "service.record_http_response(code, started_at)" in health_src

# 17. After a prediction, refresh /health so the diagnostics panel includes
#     the completed /predict request and its server-side response time.
_ask_model = tui.split("procedure TLayaApp.AskModel;", 1)[1].split(
    "procedure TLayaApp.ShowAbout;", 1
)[0]
assert _ask_model.index("RefreshBackend;") < _ask_model.index(
    "FLastStatus := 'Прогноз завершено.'"
), "server diagnostics must refresh after /predict"

# 18. Each push must get its own build; do not add a cancelling concurrency group.
assert "concurrency:" not in workflow

# 19. The health view prioritizes errors and never invents absent API values.
assert status_src.index("FactLine('!!! Помилка'") < status_src.index("FactLine('Пристрій'")
assert "LoadedCount := 'NOT_VERIFIED'" in status_src
assert "ApiFieldText(Data, 'max_loaded')" in status_src
assert "ApiFieldText(Data, 'auto_load_default')" in status_src
assert "ApiFieldText(Data, 'auto_task_detection')" in status_src
assert "ApiFieldText(Data, 'requests_total')" in status_src
assert "ApiFieldText(Data, 'requests_failed')" in status_src

# 20. Preserve fractional server response milliseconds, locale independently.
assert "FloatToStrF(Last.AsFloat, ffFixed, 8, 1, Settings)" in status_src
assert "Settings.DecimalSeparator := '.'" in status_src

# 21. FPC 3.3.1 runs model-free formatter tests on both CI targets.
view_test_path = ROOT / "tui" / "test_status_views.pas"
view_test = view_test_path.read_text(encoding="utf-8")
assert "SchemaLabelCount(Schema, 'domain') <> 6" in view_test
assert "SchemaLabelCount(Schema, 'failure') <> 8" in view_test
assert "12.5 мс" in view_test
assert "tui/test_status_views.pas" in workflow
assert workflow.count("test-status-views") >= 2

print("TUI completeness contract: OK")
