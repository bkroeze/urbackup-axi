from __future__ import annotations

from urbackup_axi.config import DEFAULT_SERVER_URL, load_config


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


def test_load_config_ignores_working_directory_dotenv(tmp_path, monkeypatch):
    clear_urbackup_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    tmp_path.joinpath(".env").write_text(
        "\n".join(
            (
                "URBACKUP_AXI_SERVER_URL=https://backup.example/x",
                "URBACKUP_AXI_USERNAME=dotenv-user",
                "URBACKUP_AXI_PASSWORD=dotenv-password",
            )
        ),
        encoding="utf-8",
    )

    cfg = load_config()

    assert cfg.server_url == DEFAULT_SERVER_URL
    assert cfg.username is None
    assert cfg.password is None


def test_load_config_reads_process_environment(tmp_path, monkeypatch):
    clear_urbackup_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    tmp_path.joinpath(".env").write_text(
        "\n".join(
            (
                "URBACKUP_AXI_SERVER_URL=https://dotenv.example/x",
                "URBACKUP_AXI_USERNAME=dotenv-user",
                "URBACKUP_AXI_PASSWORD=dotenv-password",
            )
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("URBACKUP_AXI_SERVER_URL", "https://env.example/x")
    monkeypatch.setenv("URBACKUP_AXI_USERNAME", "env-user")
    monkeypatch.setenv("URBACKUP_AXI_PASSWORD", "env-password")

    cfg = load_config()

    assert cfg.server_url == "https://env.example/x"
    assert cfg.username == "env-user"
    assert cfg.password == "env-password"


def test_load_config_reads_password_file_named_by_environment_when_direct_password_is_absent(tmp_path, monkeypatch):
    clear_urbackup_env(monkeypatch)
    monkeypatch.chdir(tmp_path)
    tmp_path.joinpath("server-password").write_text("file-password\n", encoding="utf-8")
    tmp_path.joinpath(".env").write_text(
        "\n".join(
            (
                "URBACKUP_AXI_SERVER_URL=https://backup.example/x",
                "URBACKUP_AXI_USERNAME=dotenv-user",
                "URBACKUP_AXI_PASSWORD_FILE=server-password",
            )
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("URBACKUP_AXI_SERVER_URL", "https://env.example/x")
    monkeypatch.setenv("URBACKUP_AXI_USERNAME", "env-user")
    monkeypatch.setenv("URBACKUP_AXI_PASSWORD_FILE", "server-password")

    cfg = load_config()

    assert cfg.server_url == "https://env.example/x"
    assert cfg.username == "env-user"
    assert cfg.password == "file-password"
