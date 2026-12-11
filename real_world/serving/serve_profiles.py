"""Minimal local profile server on top of Laya's Router.

* Registers every profile under a distinct name.
* Forces ``max_loaded=1``; the fine-tune is never registered over ``multilingual``.
* Serializes load/unload/predict behind one lock, because one GPU and one resident
  checkpoint are shared.
* Serves JSON only on localhost by default. No uploads, no telemetry.

Endpoints:
    GET  /health                  -> resident and registered profiles
    POST /load   {"profile": …}   -> build/evict and return loaded set
    POST /unload {"profile": …}   -> free the agent (or all when profile is null)
    POST /predict {"profile": …, "state": …, "questions": …}

Run:
    .\\.venv-cu126\\Scripts\\python.exe real_world\\serving\\serve_profiles.py \
        --profiles real_world/serving/profiles.yaml --host 127.0.0.1 --port 8765

Do not start two servers that both keep a checkpoint resident on a 4 GB GPU. If both
profiles must be reachable at the same time, run them as separate processes/services
with their own memory budget and accept the swap cost.
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "real_world" / "tools"))
from rw_common import load_yaml  # noqa: E402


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


class ProfileService:
    def __init__(self, config: Mapping[str, Any]):
        import laya
        from laya.router import Router

        router_cfg = config.get("router", {})
        profiles = config.get("profiles", {})
        enabled = {name: spec for name, spec in profiles.items() if spec.get("enabled", True)}
        if not enabled:
            raise ValueError("no enabled profiles")
        default = str(router_cfg.get("default", "multilingual"))
        if default not in enabled:
            raise ValueError("default profile %r is not enabled" % default)
        self.max_loaded = int(router_cfg.get("max_loaded", 1))
        self.device = str(router_cfg.get("device", "cuda"))
        self.profile_names = sorted(enabled)
        self.router = Router(
            models={name: spec["source"] for name, spec in enabled.items()},
            device=self.device,
            max_loaded=self.max_loaded,
            default=default,
            auto_task_detection=bool(router_cfg.get("auto_task_detection", False)),
        )
        self.lock = threading.Lock()
        self._laya = laya

    def health(self) -> Dict[str, Any]:
        with self.lock:
            return {
                "max_loaded": self.max_loaded,
                "device": self.device,
                "loaded": list(self.router.loaded()),
                "registered": self.router.registered(),
                "profiles": self.profile_names,
            }

    def load(self, profile: str) -> Dict[str, Any]:
        if profile not in self.profile_names:
            raise KeyError("unknown profile %r" % profile)
        with self.lock:
            self.router.load(profile)
            return {"loaded": list(self.router.loaded())}

    def unload(self, profile: Optional[str]) -> Dict[str, Any]:
        with self.lock:
            self.router.unload(profile)
            return {"loaded": list(self.router.loaded())}

    def predict(self, profile: str, state: Any, questions: Mapping[str, Any]) -> Dict[str, Any]:
        if profile not in self.profile_names:
            raise KeyError("unknown profile %r" % profile)
        with self.lock:
            answer = self.router.predict(state, dict(questions), model=profile)
            return _jsonable(answer)


def make_handler(service: ProfileService):
    class Handler(BaseHTTPRequestHandler):
        server_version = "LayaProfileServer/1.0"

        def log_message(self, fmt: str, *args: Any) -> None:  # keep stdout quiet
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

        def _send(self, code: int, payload: Mapping[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            return json.loads(self.rfile.read(length).decode("utf-8"))

        def do_GET(self) -> None:
            if self.path != "/health":
                self._send(404, {"error": "not found"})
                return
            try:
                self._send(200, service.health())
            except Exception as exc:  # pragma: no cover - surfaced to the caller
                self._send(500, {"error": str(exc)})

        def do_POST(self) -> None:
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
            except Exception as exc:  # pragma: no cover
                self._send(500, {"error": str(exc)})

    return Handler


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--profiles", default="real_world/serving/profiles.yaml")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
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
    service = ProfileService(config)
    if args.health_only:
        print(json.dumps(service.health(), ensure_ascii=False, indent=2))
        return 0
    server = ThreadingHTTPServer((args.host, args.port), make_handler(service))
    print("serving %s on http://%s:%d (max_loaded=%d)"
          % (",".join(service.profile_names), args.host, args.port, service.max_loaded))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
