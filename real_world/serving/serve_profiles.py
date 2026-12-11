"""Minimal local profile server on top of Laya's Router.

* Registers every profile under a distinct name.
* Forces max_loaded=1; the fine-tune is never registered over multilingual.
* Serializes load/unload/predict behind one lock.
* Serves JSON only on localhost by default. No uploads, no telemetry.

Endpoints:
    GET  /health  -> resident and registered profiles
    GET  /schema  -> canonical model questions from scripts/schema.py
    POST /load    -> load a named profile
    POST /unload  -> free one profile or all profiles
    POST /predict -> predict using a registered profile

The Pascal TUI is a separate client. It never imports or reimplements Laya internals.
Do not start two servers that both keep a checkpoint resident on a 4 GB GPU.
"""
from __future__ import annotations

import argparse
import importlib.util
import ipaddress
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "real_world" / "tools"))
from rw_common import load_yaml  # noqa: E402


def _load_questions() -> Dict[str, Any]:
    """Load the canonical task schema; never duplicate labels in the UI."""
    path = ROOT / "scripts" / "schema.py"
    spec = importlib.util.spec_from_file_location("laya_project_schema", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load scripts/schema.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    questions = getattr(module, "QUESTIONS", None)
    if not isinstance(questions, dict) or not questions:
        raise RuntimeError("scripts/schema.py does not expose a valid QUESTIONS mapping")
    return questions


def _jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    tolist = getattr(value, "tolist", None)
    if callable(tolist):
        return tolist()
    return str(value)


SERVER_VERSION = "LayaProfileServer/1.2"


def build_profile_details(specs: Mapping[str, Mapping[str, Any]]
                          ) -> Dict[str, Dict[str, Any]]:
    """Метадані профілів із profiles.yaml, без обчислень.

    Поля, яких немає в конфігурації, стають None: краще порожньо, ніж
    вигадане значення. Жодного поля тут не обчислюється.
    """
    details: Dict[str, Dict[str, Any]] = {}
    for name, raw_spec in specs.items():
        spec = raw_spec if isinstance(raw_spec, Mapping) else {}
        details[str(name)] = {
            "role": spec.get("role"),
            "description": spec.get("description"),
            "enabled": spec.get("enabled"),
            "source": spec.get("source"),
        }
    return details


class ProfileService:
    def __init__(self, config: Mapping[str, Any], device_override: Optional[str] = None,
                 auto_load_default: Optional[bool] = None,
                 config_path: str = ""):
        import laya
        from laya.router import Router

        router_cfg = config.get("router", {})
        profiles = config.get("profiles", {})
        enabled = {name: spec for name, spec in profiles.items() if spec.get("enabled", True)}
        if not enabled:
            raise ValueError("no enabled profiles")
        default = str(router_cfg.get("default", "laya-uk-tech-v1"))
        if default not in enabled:
            raise ValueError("default profile %r is not enabled" % default)
        self.default_profile = default
        configured_auto_load = bool(router_cfg.get("auto_load_default", True))
        self.auto_load_default = (configured_auto_load if auto_load_default is None
                                  else bool(auto_load_default))
        self.load_error: Optional[str] = None
        self.max_loaded = int(router_cfg.get("max_loaded", 1))
        self.device = str(device_override or router_cfg.get("device", "cuda"))
        self.profile_names = sorted(enabled)
        self.profile_specs = enabled
        self.all_profile_specs = profiles
        self.questions = _load_questions()
        self.auto_task_detection = bool(router_cfg.get("auto_task_detection", False))
        self.router = Router(
            models={name: spec["source"] for name, spec in enabled.items()},
            device=self.device,
            max_loaded=self.max_loaded,
            default=default,
            auto_task_detection=self.auto_task_detection,
        )
        self.lock = threading.Lock()
        self._laya = laya
        # Діагностика: лише лічильники, жодного впливу на inference.
        self.metrics_lock = threading.Lock()
        self.requests_total = 0
        self.requests_failed = 0
        self.last_response_ms: Optional[float] = None
        self.config_path = config_path

        # The stock multilingual model is a manual fallback. Load the local
        # technical profile before opening the HTTP listener so the TUI starts ready.
        if self.auto_load_default:
            print("[Laya] auto-loading default profile: %s" % default, flush=True)
            try:
                self.load(default)
            except Exception as exc:
                self.load_error = "%s: %s" % (type(exc).__name__, exc)
                print("[Laya] default profile load failed: %s" % self.load_error,
                      file=sys.stderr, flush=True)
            else:
                print("[Laya] default profile ready: %s" % default, flush=True)

    def health(self) -> Dict[str, Any]:
        with self.lock:
            # Laya 0.6.0 exposes both values as read-only properties, not methods.
            return {
                "max_loaded": self.max_loaded,
                "device": self.device,
                "default_profile": self.default_profile,
                "auto_load_default": self.auto_load_default,
                "load_error": self.load_error,
                "loaded": list(self.router.loaded),
                "registered": self.router.registered,
                "profiles": self.profile_names,
                # Метадані профілів уже є в profiles.yaml, але назовні не
                # потрапляли. Це ЧИТАННЯ наявної конфігурації: inference,
                # ваги й Router не змінюються.
                "profile_details": build_profile_details(self.all_profile_specs),
                "auto_task_detection": self.auto_task_detection,
                # Діагностика сервера. Час — від входу в HTTP handler до
                # формування/відправлення відповіді; це не час inference.
                "server_version": SERVER_VERSION,
                **self._diagnostics_snapshot(),
            }

    def _diagnostics_snapshot(self) -> Dict[str, Any]:
        with self.metrics_lock:
            return {
                "requests_total": self.requests_total,
                "requests_failed": self.requests_failed,
                "last_response_ms": self.last_response_ms,
                "config_path": self.config_path,
            }

    def schema(self) -> Dict[str, Any]:
        return {"questions": _jsonable(self.questions)}

    def _validate_local_checkpoint(self, profile: str) -> None:
        """Fail early with a useful message when a local checkpoint is incomplete."""
        source = str(self.profile_specs[profile]["source"])
        source_path = Path(source)
        looks_local = (source_path.is_absolute() or source.startswith(("./", "../", "artifacts/"))
                       or source_path.exists())
        if not looks_local:
            return  # e.g. the built-in Hugging Face profile named 'multilingual'

        checkpoint = source_path if source_path.is_absolute() else ROOT / source_path
        if not checkpoint.is_dir():
            raise FileNotFoundError(
                "local checkpoint directory for profile %r does not exist: %s"
                % (profile, checkpoint)
            )

        required = (
            "model.safetensors",
            "rl_agent_config.json",
            "encoder/config.json",
            "tokenizer/tokenizer.json",
        )
        missing = [name for name in required if not (checkpoint / name).is_file()]
        if missing:
            raise FileNotFoundError(
                "local checkpoint for profile %r is incomplete at %s; missing: %s. "
                "The model weights are local files and are intentionally not stored in Git."
                % (profile, checkpoint, ", ".join(missing))
            )

    def load(self, profile: str) -> Dict[str, Any]:
        if profile not in self.profile_names:
            raise KeyError("unknown profile %r" % profile)
        with self.lock:
            self.load_error = None
            try:
                self._validate_local_checkpoint(profile)
                self.router.load(profile)
            except Exception as exc:
                self.load_error = "%s: %s" % (type(exc).__name__, exc)
                raise
            return {"loaded": list(self.router.loaded)}

    def unload(self, profile: Optional[str]) -> Dict[str, Any]:
        with self.lock:
            self.router.unload(profile)
            return {"loaded": list(self.router.loaded)}

    def predict(self, profile: str, state: Any, questions: Mapping[str, Any]) -> Dict[str, Any]:
        if profile not in self.profile_names:
            raise KeyError("unknown profile %r" % profile)
        with self.lock:
            answer = self.router.predict(state, dict(questions), model=profile)
            return _jsonable(answer)


def make_handler(service: ProfileService):
    class Handler(BaseHTTPRequestHandler):

        def log_message(self, fmt: str, *args: Any) -> None:
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

        def _send(self, code: int, payload: Mapping[str, Any]) -> None:
            # Час рахується до фактичного запису тіла відповіді в сокет.
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            delivered = False
            try:
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                delivered = True
            finally:
                started = getattr(self, "_request_started_at", None)
                elapsed_ms = None
                if started is not None:
                    elapsed_ms = (time.perf_counter() - started) * 1000.0
                with service.metrics_lock:
                    service.requests_total += 1
                    if code >= 400 or not delivered:
                        service.requests_failed += 1
                    if elapsed_ms is not None:
                        service.last_response_ms = round(elapsed_ms, 3)

        def _read(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            value = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(value, dict):
                raise ValueError("request body must be a JSON object")
            return value

        def do_GET(self) -> None:
            self._request_started_at = time.perf_counter()
            try:
                if self.path == "/health":
                    self._send(200, service.health())
                elif self.path == "/schema":
                    self._send(200, service.schema())
                else:
                    self._send(404, {"error": "not found"})
            except Exception as exc:
                self._send(500, {"error": str(exc)})

        def do_POST(self) -> None:
            self._request_started_at = time.perf_counter()
            try:
                payload = self._read()
                if self.path == "/load":
                    self._send(200, service.load(str(payload["profile"])))
                elif self.path == "/unload":
                    self._send(200, service.unload(payload.get("profile")))
                elif self.path == "/predict":
                    self._send(200, service.predict(
                        str(payload["profile"]), payload["state"], payload["questions"]))
                else:
                    self._send(404, {"error": "not found"})
            except KeyError as exc:
                self._send(400, {"error": "missing or unknown field: %s" % exc})
            except Exception as exc:
                self._send(500, {"error": str(exc)})

    return Handler


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--profiles", default="real_world/serving/profiles.yaml")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--device", choices=("cpu", "cuda"), default=None,
                    help="override router.device from profiles.yaml for this server process")
    ap.add_argument("--health-only", action="store_true",
                    help="build the router and print registration, then exit")
    args = ap.parse_args()

    # This HTTP service has no authentication. Never expose it beyond loopback.
    if args.host.lower() != "localhost":
        try:
            if not ipaddress.ip_address(args.host).is_loopback:
                raise SystemExit("refusing non-loopback bind: this service has no authentication")
        except ValueError as exc:
            raise SystemExit("host must be localhost or a loopback IP address") from exc

    config = load_yaml(args.profiles)
    service = ProfileService(config, device_override=args.device,
                              config_path=str(Path(args.profiles).resolve()),
                              auto_load_default=False if args.health_only else None)
    if args.health_only:
        print(json.dumps(service.health(), ensure_ascii=False, indent=2))
        return 0
    server = ThreadingHTTPServer((args.host, args.port), make_handler(service))
    print("serving %s on http://%s:%d (device=%s, max_loaded=%d)"
          % (",".join(service.profile_names), args.host, args.port,
             service.device, service.max_loaded))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
