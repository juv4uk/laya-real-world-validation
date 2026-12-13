"""Smoke test for the project-local Laya MCP server.

Reads the ``laya`` server entry from the repository ``opencode.json``, starts it
over the MCP stdio transport exactly as OpenCode would, and checks the
handshake, the tool catalog and ``laya_status``. With ``--predict`` it also runs
one real prediction on a short Ukrainian incident, which loads the checkpoint on
first use (tens of seconds on CPU).

This never writes project data and never touches the validation splits.

Run:
    .\\.venv-cu126\\Scripts\\python.exe real_world\\tools\\rw_mcp_smoke.py
    .\\.venv-cu126\\Scripts\\python.exe real_world\\tools\\rw_mcp_smoke.py --predict
"""
from __future__ import annotations

import argparse
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "opencode.json"
SERVER_NAME = "laya"

REQUIRED_TOOLS = {
    "laya_status",
    "laya_route",
    "laya_predict",
    "laya_predict_batch",
    "laya_preset",
    "laya_decide",
}

SAMPLE_STATE = {
    "incident": (
        "Після оновлення ядра сервер не стартує. dmesg показує "
        "nvidia: module verification failed. Драйвер 550, ядро 6.8."
    )
}
SAMPLE_QUESTIONS = {
    "cause": {
        "type": "choice",
        "instructions": "Яка найімовірніша причина збою?",
        "criteria": {
            "driver_mismatch": "драйвер не відповідає ядру",
            "disk_failure": "збій диска",
            "network": "мережева проблема",
        },
    }
}


class StdioClient:
    """Minimal newline-delimited JSON-RPC client for an MCP stdio server."""

    def __init__(self, argv: List[str], env: Dict[str, str], cwd: Path) -> None:
        merged = dict(os.environ)
        merged.update({key: str(value) for key, value in env.items()})
        merged.setdefault("PYTHONUTF8", "1")
        self.proc = subprocess.Popen(
            argv,
            cwd=str(cwd),
            env=merged,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
        self.lines: "queue.Queue[str]" = queue.Queue()
        self.errors: List[str] = []
        threading.Thread(target=self._pump_stdout, daemon=True).start()
        threading.Thread(target=self._pump_stderr, daemon=True).start()
        self.next_id = 0

    def _pump_stdout(self) -> None:
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            line = line.strip()
            if line:
                self.lines.put(line)

    def _pump_stderr(self) -> None:
        assert self.proc.stderr is not None
        for line in self.proc.stderr:
            self.errors.append(line.rstrip())
            del self.errors[:-200]  # keep the tail only

    def request(self, method: str, params: Dict[str, Any],
                timeout: float) -> Dict[str, Any]:
        assert self.proc.stdin is not None
        self.next_id += 1
        request_id = self.next_id
        self.proc.stdin.write(json.dumps(
            {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
        ) + "\n")
        self.proc.stdin.flush()
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("%s did not answer in %.0fs" % (method, timeout))
            try:
                line = self.lines.get(timeout=remaining)
            except queue.Empty:
                raise TimeoutError("%s did not answer in %.0fs" % (method, timeout))
            message = json.loads(line)
            if message.get("id") == request_id:
                if "error" in message:
                    raise RuntimeError("%s failed: %s" % (method, message["error"]))
                return message.get("result", {})

    def notify(self, method: str, params: Dict[str, Any]) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.write(json.dumps(
            {"jsonrpc": "2.0", "method": method, "params": params}
        ) + "\n")
        self.proc.stdin.flush()

    def close(self) -> None:
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(5)


def load_server_config() -> Dict[str, Any]:
    if not CONFIG.is_file():
        raise SystemExit("missing project config: %s" % CONFIG)
    with open(CONFIG, encoding="utf-8") as handle:
        config = json.load(handle)
    servers = (config.get("mcp") or {}).get("servers") or {}
    if SERVER_NAME not in servers:
        raise SystemExit("opencode.json has no mcp.servers.%s entry" % SERVER_NAME)
    return servers[SERVER_NAME]


def tool_payload(result: Dict[str, Any]) -> Any:
    structured = result.get("structuredContent")
    if isinstance(structured, dict) and "result" in structured:
        value = structured["result"]
        return json.loads(value) if isinstance(value, str) else value
    content = result.get("content") or []
    if content and isinstance(content[0], dict) and content[0].get("type") == "text":
        text = content[0].get("text", "")
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text
    return structured


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predict", action="store_true",
                        help="also run one real prediction (loads the checkpoint)")
    parser.add_argument("--timeout", type=float, default=30.0,
                        help="handshake/catalog timeout in seconds (default 30)")
    args = parser.parse_args()

    server = load_server_config()
    command = server.get("command")
    if not isinstance(command, list) or not command:
        raise SystemExit("mcp.servers.%s.command must be a non-empty array" % SERVER_NAME)
    environment = server.get("environment") or {}
    cwd = ROOT

    print("[mcp-smoke] starting: %s" % " ".join(command))
    client = StdioClient(command, environment, cwd)
    started = time.monotonic()
    try:
        init = client.request("initialize", {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {"name": "rw_mcp_smoke", "version": "1"},
        }, args.timeout)
        identity = init.get("serverInfo") or {}
        client.notify("notifications/initialized", {})
        print("[mcp-smoke] handshake OK in %.1fs: %s %s"
              % (time.monotonic() - started, identity.get("name"), identity.get("version")))

        catalog = client.request("tools/list", {}, args.timeout)
        names = {tool.get("name") for tool in catalog.get("tools", [])}
        missing = sorted(REQUIRED_TOOLS - names)
        if missing:
            raise SystemExit("missing MCP tools: %s" % ", ".join(missing))
        print("[mcp-smoke] catalog OK: %d tools" % len(names))

        status = tool_payload(client.request("tools/call", {
            "name": "laya_status", "arguments": {},
        }, args.timeout))
        versions = (status or {}).get("package_versions") or {}
        print("[mcp-smoke] status OK: device=%s laya=%s torch=%s"
              % (status.get("device"), versions.get("laya"), versions.get("torch")))

        if args.predict:
            began = time.monotonic()
            answer = tool_payload(client.request("tools/call", {
                "name": "laya_predict",
                "arguments": {"state": SAMPLE_STATE, "questions": SAMPLE_QUESTIONS},
            }, args.timeout + 600))
            question = (answer or {}).get("answers", {}).get("cause", {})
            if "choice" not in question:
                raise SystemExit("prediction returned no choice: %s" % json.dumps(answer))
            print("[mcp-smoke] predict OK in %.1fs: %s (p=%.3f, model=%s)"
                  % (time.monotonic() - began, question["choice"],
                     question.get("answer_confidence", 0.0),
                     (answer.get("routing") or {}).get("model")))

        print("MCP SMOKE PASS: %s %s, %d tools"
              % (identity.get("name"), identity.get("version"), len(names)))
        return 0
    except (TimeoutError, RuntimeError, OSError) as exc:
        tail = "\n".join(client.errors[-15:])
        print("MCP SMOKE FAIL: %s" % exc, file=sys.stderr)
        if tail:
            print("server stderr tail:\n%s" % tail, file=sys.stderr)
        return 1
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
