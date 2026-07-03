"""Configuration helpers for urbackup-axi."""

from __future__ import annotations

import os
import shlex
from dataclasses import dataclass
from pathlib import Path


DEFAULT_SERVER_URL = "https://backup.barnlab.dev/x"


@dataclass(frozen=True)
class Config:
    server_url: str
    username: str | None
    password: str | None
    client_password_file: str | None


def _parse_dotenv_value(value: str) -> str:
    stripped = value.strip()
    if not stripped:
        return ""
    if stripped[0] in {"'", '"'}:
        try:
            return shlex.split(stripped, comments=False, posix=True)[0]
        except ValueError:
            return stripped[1:]

    for index, char in enumerate(stripped):
        if char == "#" and (index == 0 or stripped[index - 1].isspace()):
            return stripped[:index].rstrip()
    return stripped


def _load_dotenv(path: Path = Path(".env")) -> dict[str, str]:
    if not path.is_file():
        return {}

    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].lstrip()
        name, separator, value = line.partition("=")
        if not separator:
            continue
        name = name.strip()
        if not name:
            continue
        values[name] = _parse_dotenv_value(value)
    return values


def _env(name: str, dotenv: dict[str, str], default: str | None = None) -> str | None:
    return os.environ.get(name, dotenv.get(name, default))


def _read_password_file(path: str | None) -> str | None:
    if not path:
        return None
    return Path(path).expanduser().read_text(encoding="utf-8").strip()


def load_config() -> Config:
    dotenv = _load_dotenv()
    password = _env("URBACKUP_AXI_PASSWORD", dotenv)
    if password is None:
        password = _read_password_file(_env("URBACKUP_AXI_PASSWORD_FILE", dotenv))

    return Config(
        server_url=_env("URBACKUP_AXI_SERVER_URL", dotenv, DEFAULT_SERVER_URL) or DEFAULT_SERVER_URL,
        username=_env("URBACKUP_AXI_USERNAME", dotenv),
        password=password,
        client_password_file=_env("URBACKUP_AXI_CLIENT_PASSWORD_FILE", dotenv),
    )

