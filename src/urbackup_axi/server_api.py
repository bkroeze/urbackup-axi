"""UrBackup server web API client."""

from __future__ import annotations

import binascii
import hashlib
import json
from dataclasses import dataclass, field
from urllib import parse, request


class ServerApiError(RuntimeError):
    pass


@dataclass
class ServerApi:
    base_url: str
    username: str | None = None
    password: str | None = None
    timeout: float = 10.0
    _session: str = field(default="", init=False, repr=False)
    _logged_in: bool = field(default=False, init=False, repr=False)

    def credentials_available(self) -> bool:
        return bool(self.username and self.password)

    def get(self, action: str, params: dict[str, str] | None = None) -> dict:
        if self.credentials_available():
            self._login()
        return self._request_json(action, params or {})

    def _login(self) -> None:
        if self._logged_in:
            return

        anonymous = self._request_json("login", {}, include_session=False)
        if anonymous.get("success"):
            self._session = str(anonymous.get("session", ""))
            self._logged_in = True
            return

        if not self.username or not self.password:
            raise ServerApiError("UrBackup server credentials are not configured")

        salt = self._request_json("salt", {"username": self.username}, include_session=False)
        if "ses" not in salt:
            raise ServerApiError("UrBackup login failed: username was not accepted")

        self._session = str(salt["ses"])
        password_hash = self._password_hash(salt)
        login = self._request_json("login", {"username": self.username, "password": password_hash})
        if not login.get("success"):
            raise ServerApiError("UrBackup login failed: password was not accepted")
        if login.get("session"):
            self._session = str(login["session"])

        self._logged_in = True

    def _password_hash(self, salt: dict) -> str:
        if "salt" not in salt or "rnd" not in salt:
            raise ServerApiError("UrBackup login failed: server did not return a complete password challenge")

        password_md5_bin = hashlib.md5((str(salt["salt"]) + str(self.password)).encode()).digest()
        password_hash = binascii.hexlify(password_md5_bin).decode()
        pbkdf2_rounds = int(salt.get("pbkdf2_rounds", 0) or 0)
        if pbkdf2_rounds > 0:
            password_hash = binascii.hexlify(
                hashlib.pbkdf2_hmac(
                    "sha256",
                    password_md5_bin,
                    str(salt["salt"]).encode(),
                    pbkdf2_rounds,
                )
            ).decode()

        return hashlib.md5((str(salt["rnd"]) + password_hash).encode()).hexdigest()

    def _request_json(self, action: str, params: dict[str, str], include_session: bool = True) -> dict:
        request_params = dict(params)
        if include_session and self._session:
            request_params["ses"] = self._session

        req = request.Request(
            self._action_url(action),
            data=parse.urlencode(request_params).encode(),
            headers={
                "Accept": "application/json",
                "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            },
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=self.timeout) as response:
                raw = response.read().decode("utf-8")
        except OSError as exc:
            raise ServerApiError(str(exc)) from exc

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ServerApiError(
                f"UrBackup server returned non-JSON for action {action!r}; check URBACKUP_AXI_SERVER_URL points to the web API endpoint"
            ) from exc
        if not isinstance(data, dict):
            raise ServerApiError(f"UrBackup server returned unexpected JSON for action {action!r}")
        return data

    def _action_url(self, action: str) -> str:
        return self._api_base_url() + "?" + parse.urlencode({"a": action})

    def _api_base_url(self) -> str:
        base = self.base_url.rstrip("/")
        parts = parse.urlsplit(base)
        if parts.path in {"", "/"}:
            return base + "/x"
        return base

