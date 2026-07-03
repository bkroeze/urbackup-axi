"""Minimal UrBackup server API client scaffolding.

The UrBackup web API is session based. This module intentionally keeps the
first pass narrow so agent-facing commands can validate configuration without
leaking credentials or pretending unauthenticated server operations are safe.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from urllib import parse, request


class ServerApiError(RuntimeError):
    pass


@dataclass(frozen=True)
class ServerApi:
    base_url: str
    username: str | None = None
    password: str | None = None
    timeout: float = 10.0

    def credentials_available(self) -> bool:
        return bool(self.username and self.password)

    def get(self, action: str, params: dict[str, str] | None = None) -> dict:
        query = {"a": action}
        if params:
            query.update(params)
        url = self.base_url.rstrip("/") + "?" + parse.urlencode(query)
        req = request.Request(url, headers={"Accept": "application/json"})
        try:
            with request.urlopen(req, timeout=self.timeout) as response:
                raw = response.read().decode("utf-8")
        except OSError as exc:
            raise ServerApiError(str(exc)) from exc

        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ServerApiError(f"Server did not return JSON for action {action!r}") from exc

