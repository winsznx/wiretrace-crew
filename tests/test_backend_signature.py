"""The backend accepts only fresh, correctly signed, unreplayed gateway requests."""

from __future__ import annotations

import hashlib
import hmac
import importlib.util
import secrets
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))
spec = importlib.util.spec_from_file_location("backend_server", ROOT / "backend" / "server.py")
assert spec and spec.loader
backend = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backend)

SECRET = "s3cret-app-key"


def sign(method: str, target: str, body: bytes, ts: int | None = None, nonce: str | None = None) -> dict[str, str]:
    ts = ts or int(time.time())
    nonce = nonce or secrets.token_hex(16)
    msg = f"v2:{ts}:{nonce}:{method}:{target}:{hashlib.sha256(body).hexdigest()}"
    sig = hmac.new(SECRET.encode(), msg.encode(), hashlib.sha256).hexdigest()
    return {"X-KiroCrew-Proxy-V2": f"{ts}:{sig}", "X-KiroCrew-Proxy-Nonce": nonce}


def test_valid_signature_accepted_once() -> None:
    headers = sign("GET", "/api/status", b"")
    assert backend.verify(headers, "GET", "/api/status", b"", SECRET)
    assert not backend.verify(headers, "GET", "/api/status", b"", SECRET), "replayed nonce must be refused"


def test_tampered_requests_refused() -> None:
    headers = sign("POST", "/api/pair", b'{"a":1}')
    assert not backend.verify(headers, "POST", "/api/pair", b'{"a":2}', SECRET)
    assert not backend.verify(sign("GET", "/api/status", b""), "GET", "/api/monitors", b"", SECRET)
    assert not backend.verify(sign("GET", "/api/status", b""), "GET", "/api/status", b"", "other-secret")


def test_stale_or_missing_refused() -> None:
    assert not backend.verify(sign("GET", "/api/status", b"", ts=int(time.time()) - 600), "GET", "/api/status", b"",
                              SECRET)
    assert not backend.verify({}, "GET", "/api/status", b"", SECRET)
    assert not backend.verify(sign("GET", "/api/status", b""), "GET", "/api/status", b"", "")
