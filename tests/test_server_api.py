from __future__ import annotations

import hashlib
import json
from urllib import parse

import pytest

import urbackup_axi.server_api as server_api
from urbackup_axi.server_api import ServerApi, ServerApiError


class FakeResponse:
    def __init__(self, payload: str | dict):
        if isinstance(payload, dict):
            payload = json.dumps(payload)
        self.payload = payload.encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, _exc_type, _exc, _tb):
        return False

    def read(self) -> bytes:
        return self.payload


def request_action_and_params(req) -> tuple[str, dict[str, str]]:
    action_values = parse.parse_qs(parse.urlsplit(req.full_url).query).get("a", [])
    body = req.data.decode("utf-8") if req.data else ""
    params = {key: values[0] for key, values in parse.parse_qs(body).items()}
    return action_values[0], params


def test_get_status_performs_salt_login_and_sends_authenticated_session(monkeypatch):
    calls: list[dict[str, dict[str, str] | str]] = []
    status_response = {
        "clients": [{"id": 7, "name": "alpha", "online": True}],
        "status": "ok",
    }

    def fake_urlopen(req, timeout):
        action, params = request_action_and_params(req)
        calls.append({"action": action, "params": params})

        if action == "login" and "username" not in params:
            return FakeResponse({"success": False})
        if action == "salt":
            return FakeResponse(
                {
                    "ses": "challenge-session",
                    "salt": "server-salt-",
                    "rnd": "server-random-",
                    "pbkdf2_rounds": 0,
                }
            )
        if action == "login":
            return FakeResponse({"success": True, "session": "authenticated-session"})
        if action == "status":
            return FakeResponse(status_response)
        raise AssertionError(f"unexpected action {action!r}")

    monkeypatch.setattr(server_api.request, "urlopen", fake_urlopen)

    api = ServerApi("https://backup.example/x", username="agent", password="fake-password")

    assert api.get("status") == status_response

    salt_call = next(call for call in calls if call["action"] == "salt")
    login_call = next(
        call for call in calls if call["action"] == "login" and "username" in call["params"]
    )
    status_call = calls[-1]
    first_hash = hashlib.md5("server-salt-fake-password".encode("utf-8")).hexdigest()
    expected_password_hash = hashlib.md5(("server-random-" + first_hash).encode("utf-8")).hexdigest()

    assert salt_call["params"] == {"username": "agent"}
    assert login_call["params"] == {
        "username": "agent",
        "password": expected_password_hash,
        "ses": "challenge-session",
    }
    assert status_call == {
        "action": "status",
        "params": {"ses": "authenticated-session"},
    }


def test_non_json_response_raises_actionable_server_api_error(monkeypatch):
    def fake_urlopen(req, timeout):
        return FakeResponse("<!doctype html><title>not the API</title>")

    monkeypatch.setattr(server_api.request, "urlopen", fake_urlopen)

    api = ServerApi("https://backup.example/x")

    with pytest.raises(ServerApiError) as exc_info:
        api.get("status")

    message = str(exc_info.value)
    assert "non-JSON" in message
    assert "status" in message
    assert "URBACKUP_AXI_SERVER_URL" in message
