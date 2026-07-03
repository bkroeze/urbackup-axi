from __future__ import annotations

import json

import pytest

import urbackup_axi.cli as cli

from urbackup_axi.cli import main


URBACKUP_ENV_NAMES = (
    "URBACKUP_AXI_SERVER_URL",
    "URBACKUP_AXI_USERNAME",
    "URBACKUP_AXI_PASSWORD",
    "URBACKUP_AXI_PASSWORD_FILE",
    "URBACKUP_AXI_CLIENT_PASSWORD_FILE",
)


def clear_urbackup_env(monkeypatch):
    for name in URBACKUP_ENV_NAMES:
        monkeypatch.delenv(name, raising=False)


def write_conflicting_dotenv(path):
    path.joinpath(".env").write_text(
        "\n".join(
            (
                "URBACKUP_AXI_SERVER_URL=https://dotenv.example/x",
                "URBACKUP_AXI_USERNAME=dotenv-user",
                "URBACKUP_AXI_PASSWORD=dotenv-password",
            )
        ),
        encoding="utf-8",
    )


def set_server_credentials(monkeypatch):
    monkeypatch.setenv("URBACKUP_AXI_SERVER_URL", "https://backup.example/x")
    monkeypatch.setenv("URBACKUP_AXI_USERNAME", "env-user")
    monkeypatch.setenv("URBACKUP_AXI_PASSWORD", "env-password")


@pytest.mark.parametrize("argv", (["server", "clients"], ["server", "clients", "list"]))
def test_server_clients_list_variants_emit_status_response_json(tmp_path, monkeypatch, capsys, argv):
    clear_urbackup_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    write_conflicting_dotenv(tmp_path)
    set_server_credentials(monkeypatch)
    status_response = {
        "clients": [
            {"id": 7, "name": "alpha", "online": True},
            {"id": 8, "name": "beta", "online": False},
        ],
        "status": "ok",
    }

    class FakeServerApi:
        def __init__(self, _server_url, username, password):
            self._has_credentials = bool(username and password)

        def credentials_available(self):
            return self._has_credentials

        def get(self, action):
            assert action == "status"
            return status_response

    monkeypatch.setattr(cli, "ServerApi", FakeServerApi)

    exit_code = main(argv)

    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.err == ""
    assert json.loads(captured.out) == status_response


def test_server_status_reports_environment_configuration(tmp_path, monkeypatch, capsys):
    clear_urbackup_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    write_conflicting_dotenv(tmp_path)
    set_server_credentials(monkeypatch)

    exit_code = main(["server", "status"])

    assert exit_code == 0
    output = json.loads(capsys.readouterr().out)
    assert output["server_url"] == "https://backup.example/x"
    assert output["credentials_configured"] is True
