from __future__ import annotations

import json

import pytest
from toon import decode as decode_toon

import urbackup_axi.cli as cli

from urbackup_axi.cli import main
from urbackup_axi.clientctl import CommandResult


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
def test_server_clients_list_variants_default_to_toon(tmp_path, monkeypatch, capsys, argv):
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
    assert decode_toon(captured.out) == status_response


def test_server_status_reports_healthy_server(tmp_path, monkeypatch, capsys):
    clear_urbackup_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    write_conflicting_dotenv(tmp_path)
    set_server_credentials(monkeypatch)

    class FakeServerApi:
        def __init__(self, _server_url, username, password):
            self._has_credentials = bool(username and password)

        def credentials_available(self):
            return self._has_credentials

        def get(self, action):
            assert action == "status"
            return {"has_status_check": True}

    monkeypatch.setattr(cli, "ServerApi", FakeServerApi)

    exit_code = main(["--json", "server", "status"])

    assert exit_code == 0
    output = json.loads(capsys.readouterr().out)
    assert output == {
        "server_url": "https://backup.example/x",
        "credentials_configured": True,
        "status_check_available": True,
        "ok": True,
        "errors": [],
    }


def test_server_status_reports_active_server_errors(tmp_path, monkeypatch, capsys):
    clear_urbackup_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    set_server_credentials(monkeypatch)

    class FakeServerApi:
        def __init__(self, _server_url, _username, _password):
            pass

        def credentials_available(self):
            return True

        def get(self, action):
            assert action == "status"
            return {
                "has_status_check": True,
                "nospc_fatal": False,
                "nospc_stalled": True,
                "database_error": True,
            }

    monkeypatch.setattr(cli, "ServerApi", FakeServerApi)

    exit_code = main(["server", "status", "--json"])

    assert exit_code == 0
    output = json.loads(capsys.readouterr().out)
    assert output == {
        "server_url": "https://backup.example/x",
        "credentials_configured": True,
        "status_check_available": True,
        "ok": False,
        "errors": [
            {
                "code": "nospc_stalled",
                "message": "Server ran out of backup storage space and cleanup is stalled.",
            },
            {
                "code": "database_error",
                "message": "Server database reported corruption, an I/O error, or a full disk.",
            },
        ],
    }


def test_server_status_human_output_is_readable(tmp_path, monkeypatch, capsys):
    clear_urbackup_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    set_server_credentials(monkeypatch)

    class FakeServerApi:
        def __init__(self, _server_url, _username, _password):
            pass

        def credentials_available(self):
            return True

        def get(self, action):
            assert action == "status"
            return {"has_status_check": True, "nospc_stalled": True}

    monkeypatch.setattr(cli, "ServerApi", FakeServerApi)

    exit_code = main(["server", "status", "--human"])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.err == ""
    assert "Ok: no" in captured.out
    assert "nospc_stalled" in captured.out
    assert "cleanup is stalled" in captured.out
    assert "{" not in captured.out


def test_client_status_normalizes_json_to_default_toon(monkeypatch, capsys):
    status = {
        "internet_connected": True,
        "internet_status": "connected",
        "running_processes": [],
    }

    def fake_run_clientctl(args, *, password_file=None):
        assert args == ["status"]
        return CommandResult(args=args, returncode=0, stdout=json.dumps(status), stderr="")

    monkeypatch.setattr(cli, "run_clientctl", fake_run_clientctl)

    exit_code = main(["client", "status"])

    assert exit_code == 0
    assert decode_toon(capsys.readouterr().out) == status


@pytest.mark.parametrize(
    ("format_args", "expected_args", "expected_format"),
    (
        ([], ["list-backupdirs", "--raw"], "toon"),
        (["--json"], ["list-backupdirs", "--raw"], "json"),
        (["--human"], ["list-backupdirs"], "human"),
    ),
)
def test_backupdirs_list_supports_all_output_formats(
    monkeypatch,
    capsys,
    format_args,
    expected_args,
    expected_format,
):
    directories = {
        "dirs": [
            {
                "id": 1,
                "name": "home",
                "path": "/home",
                "flags": "follow_symlinks",
            }
        ]
    }

    def fake_run_clientctl(args, *, password_file=None):
        assert args == expected_args
        if "--raw" in args:
            stdout = json.dumps(directories)
        else:
            stdout = "PATH   NAME\n/home  home\n"
        return CommandResult(args=args, returncode=0, stdout=stdout, stderr="")

    monkeypatch.setattr(cli, "run_clientctl", fake_run_clientctl)

    exit_code = main(["client", "backupdirs", "list", *format_args])

    output = capsys.readouterr().out
    assert exit_code == 0
    if expected_format == "toon":
        assert decode_toon(output) == directories
    elif expected_format == "json":
        assert json.loads(output) == directories
    else:
        assert output == "PATH   NAME\n/home  home\n"


def test_dry_run_human_output(monkeypatch, capsys):
    monkeypatch.setattr(
        cli,
        "run_clientctl",
        lambda *_args, **_kwargs: pytest.fail("dry run executed client command"),
    )

    exit_code = main(
        ["--human", "client", "backup", "start", "--type", "incremental", "--dry-run"]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert output == (
        "Dry run: yes\n"
        "Command: urbackupclientctl start --incremental\n"
    )
