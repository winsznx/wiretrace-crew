"""Pairing state shared by the app backend and the MCP server.

The Crew app pairs with one Wiretrace workspace. The credential is stored in the app's own data
folder (`<Crew data home>/apps/wiretrace/data/link/link.json`, mode 600). The `link` folder is
declared in `agentReadOnlyDirs`, so agent file tools cannot rewrite it.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

APP_NAME = "wiretrace"
TIMEOUT = 20.0


def data_home() -> Path:
    return Path(os.environ.get("KIROCREW_HOME") or Path.home() / ".kiro" / "crew")


def link_path() -> Path:
    return data_home() / "apps" / APP_NAME / "data" / "link" / "link.json"


class NotPaired(Exception):
    pass


def validate_api_base(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Wiretrace API URL must start with http:// or https://")
    if parsed.scheme == "http" and parsed.hostname not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("plain http is only allowed for a local Wiretrace API")
    return f"{parsed.scheme}://{parsed.netloc}"


def load_link() -> dict[str, Any]:
    path = link_path()
    if not path.is_file():
        raise NotPaired("Connect to your local Wiretrace runner. Pair this app from the Wiretrace page in Crew.")
    return json.loads(path.read_text(encoding="utf-8"))


def save_link(data: dict[str, Any]) -> None:
    path = link_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh)
    os.replace(tmp, path)


def clear_link() -> None:
    link_path().unlink(missing_ok=True)


def pair(api_base: str, pairing_token: str) -> dict[str, Any]:
    base = validate_api_base(api_base)
    resp = httpx.post(f"{base}/api/v1/crew/pair", json={"pairing_token": pairing_token, "name": "Kiro Crew"},
                      timeout=TIMEOUT)
    if resp.status_code != 200:
        detail = resp.json().get("detail") if resp.headers.get("content-type", "").startswith("application/") else ""
        raise ValueError(detail or f"pairing failed ({resp.status_code})")
    data = resp.json()["data"]
    link = {"api_base": base, "credential": data["credential"], "workspace_id": data["workspace_id"],
            "crew_link_id": data["crew_link_id"]}
    save_link(link)
    return {k: v for k, v in link.items() if k != "credential"}


class WiretraceClient:
    """Calls the Wiretrace API with the Crew link credential. Raises on non-2xx with the API's own detail."""

    def __init__(self) -> None:
        link = load_link()
        self.base = link["api_base"] + "/api/v1"
        self.headers = {"Authorization": f"Bearer {link['credential']}"}

    def request(self, method: str, path: str, body: dict[str, Any] | None = None,
                params: dict[str, Any] | None = None) -> Any:
        resp = httpx.request(method, self.base + path, json=body, params=params, headers=self.headers,
                             timeout=TIMEOUT)
        if resp.status_code >= 400:
            try:
                problem = resp.json()
                message = problem.get("detail") or problem.get("title")
                code = problem.get("code")
            except ValueError:
                message, code = resp.text[:300], "http_error"
            raise ApiProblem(resp.status_code, code or "http_error", message or f"HTTP {resp.status_code}")
        return resp.json()["data"]


class ApiProblem(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
