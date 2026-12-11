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

# --- Повнота відображення моделі -----------------------------------------
#
# TUI мусить показувати ВСІ поля /health, а не частину. Раніше шість полів
# завантажувалися й викидалися.

for field in ("max_loaded", "auto_load_default", "registered", "device",
              "default_profile", "load_error", "loaded", "profiles"):
    assert f"'{field}'" in tui, f"TUI не читає поле /health: {field}"

# load_error мусить бути в ПОСТІЙНІЙ панелі, а не лише в статусі:
# статус перезаписується наступною дією, і причина зникає.
assert "FProfileLoadError" in tui, "немає постійного поля для load_error"
assert "Помилка:        " in tui, "load_error не виводиться в панелі стану"

# Схема мусить ПОКАЗУВАТИСЯ, а не лише перевірятися на непорожність.
assert "procedure TLayaApp.ShowSchema;" in tui, "немає огляду схеми"
assert "cmLayaSchema" in tui, "огляд схеми не підключено до меню"

# Підписи міток не дублюються в Pascal — тільки з /schema.
for leaked in ("build_toolchain", "application_logic", "user_interface",
               "build_failure", "initialization_failure"):
    assert leaked not in tui, (
        f"підпис мітки {leaked!r} задубльовано в Pascal — має братися з /schema"
    )

# Деталі прогнозу.
for detail in ("FLastAnswerMillis", "FLastAnswerBytes", "FLastAnswerProfile",
               "FLastAnswerJson"):
    assert detail in tui, f"немає деталі прогнозу: {detail}"

print("VYSHNIA_MODEL_VISIBILITY=PASS")

# --- Метадані профілів -----------------------------------------------------
#
# /health тепер віддає profile_details. TUI мусить їх читати й показувати.

assert "profile_details" in tui, "TUI не читає profile_details"
assert "FProfileRoles" in tui, "немає поля для ролі профілю"
assert "FProfileDescriptions" in tui, "немає поля для опису профілю"
assert "auto_task_detection" in tui, "TUI не читає auto_task_detection"
assert "Роль:" in tui, "роль профілю не виводиться в панелі"

# Метадані не вигадуються — вони з profiles.yaml через API.
for invented in ("scoped_research", "general_default", "replication_control"):
    assert invented not in tui, (
        f"роль {invented!r} зашита в Pascal — має приходити з profile_details"
    )

print("VYSHNIA_PROFILE_METADATA=PASS")

# --- Діагностика ----------------------------------------------------------
#
# Критерій «діагностика» з промпта: версія бекенду, лічильники, шлях.

assert "procedure TLayaApp.ShowDiagnostics;" in tui, "немає вікна діагностики"
assert "cmLayaDiag" in tui, "діагностика не підключена до меню"
for counter in ("HttpRequestCount", "HttpFailureCount", "HttpLastMillis",
                "ServerVersion"):
    assert counter in tui, f"немає лічильника діагностики: {counter}"
assert "profiles.yaml" in tui, "діагностика не показує шлях до конфігурації"

print("VYSHNIA_DIAGNOSTICS=PASS")
