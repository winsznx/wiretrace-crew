"""Wiretrace Crew app backend.

Serves the app page through the Crew gateway's reverse proxy (`/apps/wiretrace/api/...`). Every
request except the health probe must carry a valid gateway signature (`X-KiroCrew-Proxy-V2` with
a single-use nonce), so other local processes cannot call this backend directly.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import sys
import threading
import time
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))

from wiretrace_link import ApiProblem, NotPaired, WiretraceClient, clear_link, load_link, pair  # noqa: E402

MAX_SKEW = 60
MAX_BODY = 64 * 1024
UUID = re.compile(r"^[0-9a-f-]{36}$")


class NonceCache:
    def __init__(self, size: int = 4096) -> None:
        self._seen: OrderedDict[str, float] = OrderedDict()
        self._lock = threading.Lock()
        self._size = size

    def consume(self, nonce: str) -> bool:
        now = time.time()
        with self._lock:
            for key, ts in list(self._seen.items()):
                if now - ts > 2 * MAX_SKEW:
                    del self._seen[key]
                else:
                    break
            if nonce in self._seen:
                return False
            self._seen[nonce] = now
            while len(self._seen) > self._size:
                self._seen.popitem(last=False)
            return True


NONCES = NonceCache()


def verify(headers: Any, method: str, target: str, body: bytes, secret: str) -> bool:
    """Gateway v2 signature: hmac_sha256(secret, "v2:<ts>:<nonce>:<method>:<target>:<sha256(body)>")."""
    value = headers.get("X-KiroCrew-Proxy-V2", "")
    nonce = headers.get("X-KiroCrew-Proxy-Nonce", "")
    if not secret or ":" not in value or not re.fullmatch(r"[0-9a-f]{32}", nonce):
        return False
    ts, _, sig = value.partition(":")
    if not (ts.isascii() and ts.isdigit()) or abs(time.time() - int(ts)) > MAX_SKEW:
        return False
    msg = f"v2:{ts}:{nonce}:{method}:{target}:{hashlib.sha256(body).hexdigest()}"
    expected = hmac.new(secret.encode(), msg.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected.encode(), sig.encode("utf-8", "surrogatepass")):
        return False
    return NONCES.consume(nonce)


class Handler(BaseHTTPRequestHandler):
    server_version = "wiretrace-crew/0.1"

    def log_message(self, fmt: str, *args: Any) -> None:
        sys.stderr.write("wiretrace-crew %s\n" % (fmt % args))

    def _send(self, status: int, payload: Any) -> None:
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _body(self) -> bytes:
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            raise ValueError("request body too large")
        return self.rfile.read(length) if length else b""

    def _handle(self, method: str) -> None:
        try:
            body = self._body()
        except ValueError as exc:
            self._send(413, {"error": str(exc)})
            return
        path = self.path.split("?", 1)[0]
        if path in ("/health", "/api/health"):
            self._send(200, {"status": "ok"})
            return
        if not verify(self.headers, method, self.path, body, os.environ.get("KIROCREW_PROXY_SECRET", "")):
            self._send(401, {"error": "unsigned request"})
            return
        try:
            payload = json.loads(body) if body else {}
            status, result = route(method, path, payload)
        except NotPaired as exc:
            status, result = 409, {"error": "not_paired", "message": str(exc)}
        except ApiProblem as exc:
            status, result = exc.status, {"error": exc.code, "message": exc.message}
        except ValueError as exc:
            status, result = 422, {"error": "invalid", "message": str(exc)}
        except Exception as exc:  # noqa: BLE001 - always answer the page with a structured error
            status, result = 502, {"error": "upstream", "message": f"Wiretrace API unreachable: {type(exc).__name__}"}
        self._send(status, result)

    def do_GET(self) -> None:  # noqa: N802
        self._handle("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._handle("POST")

    def do_DELETE(self) -> None:  # noqa: N802
        self._handle("DELETE")


def route(method: str, path: str, payload: dict[str, Any]) -> tuple[int, Any]:
    if path == "/api/status" and method == "GET":
        try:
            link = load_link()
        except NotPaired as exc:
            return 200, {"paired": False, "message": str(exc)}
        client = WiretraceClient()
        try:
            status = client.request("GET", "/crew/status")
            return 200, {"paired": True, "api_base": link["api_base"], **status}
        except ApiProblem as exc:
            return 200, {"paired": True, "api_base": link["api_base"], "error": exc.message}
        except Exception:  # noqa: BLE001
            return 200, {"paired": True, "api_base": link["api_base"], "error": "Wiretrace API unreachable"}
    if path == "/api/pair" and method == "POST":
        return 200, pair(str(payload.get("api_base", "")), str(payload.get("pairing_token", "")))
    if path == "/api/pair" and method == "DELETE":
        clear_link()
        return 200, {"paired": False}
    client = WiretraceClient()
    if path == "/api/investigations" and method == "GET":
        return 200, client.request("GET", "/crew/investigations", params={"limit": 20})
    match = re.fullmatch(r"/api/investigations/([0-9a-f-]{36})", path)
    if match and method == "GET":
        return 200, client.request("GET", f"/crew/investigations/{match.group(1)}")
    match = re.fullmatch(r"/api/investigations/([0-9a-f-]{36})/link", path)
    if match and method == "POST":
        return 200, client.request("POST", f"/crew/investigations/{match.group(1)}/link",
                                   {"crew_session_id": str(payload.get("crew_session_id", ""))[:200]})
    if path == "/api/monitors" and method == "GET":
        return 200, client.request("GET", "/crew/monitors")
    return 404, {"error": "not_found"}


def main() -> None:
    port = int(os.environ.get("PORT", "0"))
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    sys.stderr.write(f"wiretrace-crew backend listening on 127.0.0.1:{httpd.server_address[1]}\n")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
