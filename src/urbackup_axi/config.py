"""Configuration helpers for urbackup-axi."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


DEFAULT_SERVER_URL = "https://backup.barnlab.dev/x"


@dataclass(frozen=True)
class Config:
    server_url: str
    username: str | None
    password: str | None
    client_password_file: str | None


def _read_password_file(path: str | None) -> str | None:
    if not path:
        return None
    return Path(path).expanduser().read_text(encoding="utf-8").strip()


def load_config() -> Config:
    password = os.environ.get("URBACKUP_AXI_PASSWORD")
    if password is None:
        password = _read_password_file(os.environ.get("URBACKUP_AXI_PASSWORD_FILE"))

    return Config(
        server_url=os.environ.get("URBACKUP_AXI_SERVER_URL", DEFAULT_SERVER_URL) or DEFAULT_SERVER_URL,
        username=os.environ.get("URBACKUP_AXI_USERNAME"),
        password=password,
        client_password_file=os.environ.get("URBACKUP_AXI_CLIENT_PASSWORD_FILE"),
    )
