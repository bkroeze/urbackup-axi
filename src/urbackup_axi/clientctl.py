"""Thin, safe wrapper around urbackupclientctl."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass


class ClientCtlError(RuntimeError):
    pass


@dataclass(frozen=True)
class CommandResult:
    args: list[str]
    returncode: int
    stdout: str
    stderr: str


def binary_path() -> str | None:
    return shutil.which("urbackupclientctl")


def run_clientctl(args: list[str], *, password_file: str | None = None) -> CommandResult:
    binary = binary_path()
    if not binary:
        raise ClientCtlError("urbackupclientctl was not found on PATH")

    cmd = [binary, *args]
    if password_file:
        cmd.extend(["--pw-file", password_file])

    completed = subprocess.run(
        cmd,
        check=False,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return CommandResult(
        args=cmd,
        returncode=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )


def format_command(args: list[str]) -> str:
    return " ".join(_shell_quote(arg) for arg in args)


def _shell_quote(value: str) -> str:
    if not value:
        return "''"
    if all(ch.isalnum() or ch in "@%_+=:,./-" for ch in value):
        return value
    return "'" + value.replace("'", "'\"'\"'") + "'"

