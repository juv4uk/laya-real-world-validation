"""Small source-contract checks for the Laya TUI/backend boundary."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
source = (ROOT / "real_world" / "serving" / "serve_profiles.py").read_text(encoding="utf-8")
ast.parse(source)
assert "def _load_questions" in source
assert 'elif self.path == "/schema"' in source
assert 'ap.add_argument("--device"' in source
assert "refusing non-loopback bind" in source

tui = (ROOT / "tui" / "laya-tui.pas").read_text(encoding="utf-8")
for required in (
    "HttpGet('/health')",
    "HttpGet('/schema')",
    "HttpPost('/load'",
    "HttpPost('/unload'",
    "HttpPost('/predict'",
    "SetConsoleOutputCP(65001)",
    "procedure RunPrediction",
):
    assert required in tui, f"missing TUI contract token: {required}"

print("Laya TUI/backend source contract: PASS")
