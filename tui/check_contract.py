"""Source-contract checks for the Free Vision TUI/backend boundary."""
import ast
import re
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
BRAND_HEAD = "NewSubMenu(BrandMark + ' ~V~yshnia'"
assert BRAND_HEAD in menu, "Vyshnia must be the leftmost brand menu"
assert menu.index(BRAND_HEAD) < menu.index(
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

# --- Знак бренду Vyshnia у верхньому меню ---------------------------------
#
# Перевіряємо джерело, а не картинку: збірка тут неможлива, тож контракт
# тримається на тексті програми.

tui_source = (ROOT / "tui" / "laya-tui.pas").read_text(encoding="utf-8")

# 1. Меню бренду лишається найпершим зліва і використовує знак, не літерал.

# 2. Три режими показані й усі три мають константу.
for constant in ("BRAND_BRAILLE", "BRAND_BLOCKS", "BRAND_ASCII"):
    assert f"{constant}: UnicodeString" in tui_source, f"немає константи {constant}"

# 3. Типовий режим — braille: п'ять символів U+2800..U+28FF.
braille_line = next(
    line for line in tui_source.splitlines() if line.strip().startswith("BRAND_BRAILLE")
)
assert braille_line.count("#$28") == 5, (
    "знак мусить бути рівно 5 символів braille — по одній клітинці кожен"
)

# 4. Відкат доступний і через аргумент, і через середовище.
assert "LAYA_BRAND" in tui_source, "немає змінної середовища для відкату"
assert "'--brand='" in tui_source, "немає аргументу --brand="
assert "--brand braille|blocks|ascii" in tui_source, "--help мусить згадувати --brand"

# 5. README показує той самий знак, що й код — інакше документація бреше.
readme = (ROOT / "tui" / "README.md").read_text(encoding="utf-8")
codes = re.findall(r"#\$([0-9A-Fa-f]{4})", braille_line)
assert len(codes) == 5, "у константі мусить бути п'ять кодів"
mark = "".join(chr(int(code, 16)) for code in codes)
assert mark in readme, f"README мусить показувати той самий знак: {mark!r}"

print("VYSHNIA_BRAND_CONTRACT=PASS")
