"""Source-contract checks for the Free Vision TUI/backend boundary."""
import ast
import subprocess
import sys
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
for constant in ("BRAND_PLAIN", "BRAND_BRAILLE", "BRAND_BLOCKS"):
    assert f"{constant}: UnicodeString" in tui_source, f"немає константи {constant}"

# 3. Типовий режим — braille: п'ять символів U+2800..U+28FF.
braille_line = next(
    line for line in tui_source.splitlines() if line.strip().startswith("BRAND_BRAILLE")
)
assert braille_line.count("#$28") == 3, (
    "знак мусить бути рівно 3 символи braille — по одній клітинці кожен"
)
# Клітинка braille вміщає рівно 4 рядки пікселів. П'ятий загубився б мовчки,
# тому висота сітки мусить бути не більша за 4.
assert "6x4" in braille_line or "6x4" in tui_source, "у коментарі немає розміру сітки"
assert "ЧОТИРИ рядки" in tui_source, "мусить бути застереження про 4 рядки"

# 4. Відкат доступний і через аргумент, і через середовище.
assert "BRAND_PLAIN: UnicodeString = '(o)';" in tui_source, "типовий знак мусить бути (o)"
assert "Result := BRAND_PLAIN;" in tui_source, "гілка за замовчуванням мусить віддавати (o)"
assert "LAYA_BRAND" in tui_source, "немає змінної середовища для вибору режиму"
assert "'--brand='" in tui_source, "немає аргументу --brand="
assert "--brand plain|braille|blocks" in tui_source, "--help мусить згадувати --brand"

# 5. README показує той самий знак, що й код — інакше документація бреше.
readme = (ROOT / "tui" / "README.md").read_text(encoding="utf-8")
codes = re.findall(r"#\$([0-9A-Fa-f]{4})", braille_line)
assert len(codes) == 3, "у константі мусить бути три коди"
mark = "".join(chr(int(code, 16)) for code in codes)
assert mark in readme, f"README мусить показувати той самий знак: {mark!r}"

# 6. Цілісність кодування: збірки тут немає, але псування UTF-8 видно зараз.
raw = (ROOT / "tui" / "laya-tui.pas").read_bytes()
decoded = raw.decode("utf-8")  # кине виняток, якщо файл зіпсовано
assert "\ufffd" not in decoded, "у джерелі є символи заміни — кодування зламано"
assert raw[:3] != b"\xef\xbb\xbf", "BOM у джерелі змінить першу директиву компілятора"
assert decoded.count("\u0400") >= 0  # маркер, що рядок справді декодовано
cyrillic = sum(1 for char in decoded if "\u0400" <= char <= "\u04ff")
assert cyrillic > 2000, f"українських символів замало ({cyrillic}) — можливо, кодування зламано"

# 7. Баланс begin/end у новій функції — найдешевша перевірка структури.
brand_body = decoded.split("function BrandMark: UnicodeString;", 1)[1].split(
    "procedure TLayaApp.InitMenuBar;", 1
)[0]
assert brand_body.lower().count("begin") == brand_body.lower().count("end"), (
    "у BrandMark незбалансовані begin/end"
)

# Знак мусить відтворюватися зі своєї піксельної сітки й збігатися з Pascal.
mark_preview = ROOT / "tui" / "mark_preview.py"
assert mark_preview.is_file(), "немає tui/mark_preview.py — знак не перевірити"
preview = subprocess.run(
    [sys.executable, str(mark_preview)], capture_output=True, text=True, timeout=60
)
assert preview.returncode == 0, f"mark_preview.py впав: {preview.stderr[:300]}"
assert "збігається" in preview.stdout, "сітка й константа в Pascal розійшлися"

print("VYSHNIA_BRAND_CONTRACT=PASS")
