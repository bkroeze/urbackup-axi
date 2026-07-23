"""Command line interface for urbackup-axi."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from toon import encode as encode_toon

from urbackup_axi import __version__
from urbackup_axi.clientctl import (
    ClientCtlError,
    CommandResult,
    binary_path,
    format_command,
    run_clientctl,
)
from urbackup_axi.config import load_config
from urbackup_axi.server_api import ServerApi, ServerApiError


BACKUP_TYPES = {
    "incremental": "--incremental",
    "full": "--full",
    "incr-file": "--incremental",
    "full-file": "--full",
}


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not hasattr(args, "output_format"):
        args.output_format = "toon"
    try:
        return args.func(args)
    except (ClientCtlError, ServerApiError) as exc:
        return emit_error(str(exc), args)


def build_parser() -> argparse.ArgumentParser:
    output_options = argparse.ArgumentParser(add_help=False)
    output_group = output_options.add_mutually_exclusive_group()
    output_group.add_argument(
        "--json",
        dest="output_format",
        action="store_const",
        const="json",
        default=argparse.SUPPRESS,
        help="Emit JSON instead of the default TOON output",
    )
    output_group.add_argument(
        "--human",
        dest="output_format",
        action="store_const",
        const="human",
        default=argparse.SUPPRESS,
        help="Emit human-readable text instead of TOON",
    )

    parser = argparse.ArgumentParser(prog="urbackup-axi", parents=[output_options])
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    doctor = subparsers.add_parser(
        "doctor",
        help="Check local prerequisites and configuration",
        parents=[output_options],
    )
    doctor.set_defaults(func=cmd_doctor)

    client = subparsers.add_parser(
        "client",
        help="Local UrBackup client operations",
        parents=[output_options],
    )
    client_sub = client.add_subparsers(dest="client_command", required=True)

    status = client_sub.add_parser(
        "status",
        help="Show local backup status",
        parents=[output_options],
    )
    status.set_defaults(func=cmd_client_status)

    backup = client_sub.add_parser(
        "backup",
        help="Start local backups",
        parents=[output_options],
    )
    backup_sub = backup.add_subparsers(dest="backup_command", required=True)
    backup_start = backup_sub.add_parser(
        "start",
        help="Start a local backup",
        parents=[output_options],
    )
    backup_start.add_argument(
        "--type",
        choices=sorted(BACKUP_TYPES),
        default="incremental",
        help="Local urbackupclientctl supports incremental/full; file/image scope is controlled by client/server settings.",
    )
    backup_start.add_argument("--non-blocking", action="store_true")
    backup_start.add_argument("--dry-run", action="store_true")
    backup_start.set_defaults(func=cmd_client_backup_start)

    backupdirs = client_sub.add_parser(
        "backupdirs",
        help="Manage local backup directories",
        parents=[output_options],
    )
    backupdirs_sub = backupdirs.add_subparsers(dest="backupdirs_command", required=True)

    backupdirs_list = backupdirs_sub.add_parser(
        "list",
        help="List local backup directories",
        parents=[output_options],
    )
    backupdirs_list.set_defaults(func=cmd_backupdirs_list)

    backupdirs_add = backupdirs_sub.add_parser(
        "add",
        help="Add a local backup directory",
        parents=[output_options],
    )
    backupdirs_add.add_argument("path")
    backupdirs_add.add_argument("--name")
    backupdirs_add.add_argument("--optional", action="store_true")
    backupdirs_add.add_argument("--one-filesystem", action="store_true")
    backupdirs_add.add_argument("--require-snapshot", action="store_true")
    backupdirs_add.add_argument("--dry-run", action="store_true")
    backupdirs_add.set_defaults(func=cmd_backupdirs_add)

    backupdirs_remove = backupdirs_sub.add_parser(
        "remove",
        help="Remove a local backup directory",
        parents=[output_options],
    )
    backupdirs_remove.add_argument("path_or_name")
    backupdirs_remove.add_argument(
        "--name",
        action="store_true",
        help="Treat PATH_OR_NAME as a backup directory name",
    )
    backupdirs_remove.add_argument("--dry-run", action="store_true")
    backupdirs_remove.set_defaults(func=cmd_backupdirs_remove)

    server = subparsers.add_parser(
        "server",
        help="UrBackup server API operations",
        parents=[output_options],
    )
    server_sub = server.add_subparsers(dest="server_command", required=True)

    server_status = server_sub.add_parser(
        "status",
        help="Show server health and active errors",
        parents=[output_options],
    )
    server_status.set_defaults(func=cmd_server_status)

    clients = server_sub.add_parser(
        "clients",
        help="List server clients",
        parents=[output_options],
    )
    clients.set_defaults(func=cmd_server_clients_list)
    clients_sub = clients.add_subparsers(dest="server_clients_command")
    clients_list = clients_sub.add_parser(
        "list",
        help="List server clients",
        parents=[output_options],
    )
    clients_list.set_defaults(func=cmd_server_clients_list)

    return parser


def cmd_doctor(args: argparse.Namespace) -> int:
    cfg = load_config()
    checks = []

    clientctl = binary_path()
    if clientctl:
        result = run_clientctl(["--version"], password_file=cfg.client_password_file)
        clientctl_ok = True
        version_text = (result.stdout or result.stderr).strip()
        version = version_text.splitlines()[0] if version_text else clientctl
    else:
        clientctl_ok = False
        version = "not found"

    checks.append({"name": "urbackupclientctl", "ok": clientctl_ok, "detail": version})
    checks.append({"name": "server_url", "ok": bool(cfg.server_url), "detail": cfg.server_url})
    checks.append({"name": "server_credentials", "ok": bool(cfg.username and cfg.password), "detail": "configured" if cfg.username and cfg.password else "not configured"})

    emit_data({"ok": all(item["ok"] for item in checks[:2]), "checks": checks}, args)
    return 0 if all(item["ok"] for item in checks[:2]) else 1


def cmd_client_status(args: argparse.Namespace) -> int:
    cfg = load_config()
    return emit_result(
        run_clientctl(["status"], password_file=cfg.client_password_file),
        args,
    )


def cmd_backupdirs_list(args: argparse.Namespace) -> int:
    cfg = load_config()
    cmd = ["list-backupdirs"]
    if args.output_format != "human":
        cmd.append("--raw")
    return emit_result(
        run_clientctl(cmd, password_file=cfg.client_password_file),
        args,
    )


def cmd_backupdirs_add(args: argparse.Namespace) -> int:
    cfg = load_config()
    cmd = ["add-backupdir", "--path", args.path]
    if args.name:
        cmd.extend(["--name", args.name])
    if args.optional:
        cmd.append("--optional")
    if args.one_filesystem:
        cmd.append("--one-filesystem")
    if args.require_snapshot:
        cmd.append("--require-snapshot")
    return maybe_run(cmd, args, cfg.client_password_file)


def cmd_backupdirs_remove(args: argparse.Namespace) -> int:
    cfg = load_config()
    selector = "--name" if args.name else "--path"
    cmd = ["remove-backupdir", selector, args.path_or_name]
    return maybe_run(cmd, args, cfg.client_password_file)


def cmd_client_backup_start(args: argparse.Namespace) -> int:
    cfg = load_config()
    cmd = ["start", BACKUP_TYPES[args.type]]
    if args.non_blocking:
        cmd.append("--non-blocking")
    return maybe_run(cmd, args, cfg.client_password_file)


def cmd_server_status(args: argparse.Namespace) -> int:
    cfg = load_config()
    api = ServerApi(cfg.server_url, cfg.username, cfg.password)
    credentials_configured = api.credentials_available()
    output = {
        "server_url": cfg.server_url,
        "credentials_configured": credentials_configured,
        "status_check_available": False,
        "ok": None,
        "errors": [],
    }

    if credentials_configured:
        status = api.get("status")
        output["status_check_available"] = bool(status.get("has_status_check"))
        output["errors"] = [
            {"code": code, "message": message}
            for code, message in (
                (
                    "nospc_fatal",
                    "Server ran out of backup storage space and cannot continue backups.",
                ),
                (
                    "nospc_stalled",
                    "Server ran out of backup storage space and cleanup is stalled.",
                ),
                (
                    "database_error",
                    "Server database reported corruption, an I/O error, or a full disk.",
                ),
            )
            if status.get(code)
        ]
        if output["status_check_available"]:
            output["ok"] = not output["errors"]
        else:
            output["note"] = "Authenticated user or server did not expose server status checks."
    else:
        output["note"] = (
            "Set URBACKUP_AXI_USERNAME and URBACKUP_AXI_PASSWORD "
            "or URBACKUP_AXI_PASSWORD_FILE to check server health."
        )

    emit_data(output, args)
    return 0


def cmd_server_clients_list(args: argparse.Namespace) -> int:
    cfg = load_config()
    api = ServerApi(cfg.server_url, cfg.username, cfg.password)
    if not api.credentials_available():
        return emit_error(
            "Set URBACKUP_AXI_USERNAME and URBACKUP_AXI_PASSWORD "
            "or URBACKUP_AXI_PASSWORD_FILE",
            args,
        )
    data = api.get("status")
    emit_data(data, args, human=format_server_clients(data))
    return 0


def maybe_run(
    cmd: list[str],
    args: argparse.Namespace,
    password_file: str | None,
) -> int:
    if args.dry_run:
        full = ["urbackupclientctl", *cmd]
        if password_file:
            full.extend(["--pw-file", password_file])
        emit_data({"dry_run": True, "command": format_command(full)}, args)
        return 0
    return emit_result(
        run_clientctl(cmd, password_file=password_file),
        args,
    )


def emit_data(
    data: Any,
    args: argparse.Namespace,
    *,
    human: str | None = None,
) -> None:
    if args.output_format == "json":
        print(json.dumps(data, indent=2, sort_keys=True))
    elif args.output_format == "human":
        print(human if human is not None else format_human(data))
    else:
        print(encode_toon(data))


def emit_error(message: str, args: argparse.Namespace) -> int:
    if args.output_format == "human":
        print(f"Error: {message}", file=sys.stderr)
    else:
        emit_data({"error": message}, args)
    return 2


def emit_result(result: CommandResult, args: argparse.Namespace) -> int:
    parsed = parse_json_output(result.stdout)
    if args.output_format == "human" and parsed is None:
        if result.stdout:
            print(result.stdout, end="")
        if result.stderr:
            print(result.stderr, end="", file=sys.stderr)
        return result.returncode

    if parsed is None:
        data: Any = {"output": result.stdout.strip()} if result.stdout.strip() else {}
    else:
        data = parsed

    stderr = result.stderr.strip()
    if stderr:
        key = "error" if result.returncode else "warning"
        if isinstance(data, dict):
            data = {**data, key: stderr}
        else:
            data = {"result": data, key: stderr}
    if data == {}:
        data = {"ok": result.returncode == 0}

    emit_data(data, args)
    return result.returncode


def parse_json_output(output: str) -> Any | None:
    if not output.strip():
        return None
    try:
        return json.loads(output)
    except json.JSONDecodeError:
        return None


def format_server_clients(data: dict[str, Any]) -> str:
    clients = data.get("status", data.get("clients", []))
    if not isinstance(clients, list):
        return format_human({"clients": []})

    fields = ("id", "name", "online", "file_ok", "image_ok", "lastseen")
    rows = [
        {field: client[field] for field in fields if field in client}
        for client in clients
        if isinstance(client, dict)
    ]
    return format_human({"clients": rows})


def format_human(data: Any) -> str:
    return "\n".join(_human_lines(data))


def _human_lines(data: Any) -> list[str]:
    if isinstance(data, dict):
        if not data:
            return ["No data."]
        lines = []
        for key, value in data.items():
            label = str(key).replace("_", " ").capitalize()
            if _is_scalar(value):
                lines.append(f"{label}: {_format_scalar(value)}")
            elif isinstance(value, list) and not value:
                lines.append(f"{label}: none")
            else:
                lines.append(f"{label}:")
                lines.extend(f"  {line}" for line in _human_lines(value))
        return lines

    if isinstance(data, list):
        if not data:
            return ["None"]
        if all(isinstance(item, dict) for item in data):
            return _human_table(data)

        lines = []
        for item in data:
            item_lines = _human_lines(item)
            lines.append(f"- {item_lines[0]}")
            lines.extend(f"  {line}" for line in item_lines[1:])
        return lines

    return [_format_scalar(data)]


def _human_table(rows: list[dict[str, Any]]) -> list[str]:
    columns = list(dict.fromkeys(key for row in rows for key in row))
    cell_rows = [
        [_format_scalar(row.get(column)) for column in columns]
        for row in rows
    ]
    headers = [column.replace("_", " ").upper() for column in columns]
    widths = [
        max(len(headers[index]), *(len(row[index]) for row in cell_rows))
        for index in range(len(columns))
    ]
    lines = [
        "  ".join(header.ljust(width) for header, width in zip(headers, widths)),
        "  ".join("-" * width for width in widths),
    ]
    lines.extend(
        "  ".join(cell.ljust(width) for cell, width in zip(row, widths))
        for row in cell_rows
    )
    return lines


def _is_scalar(value: Any) -> bool:
    return value is None or isinstance(value, (bool, int, float, str))


def _format_scalar(value: Any) -> str:
    if value is True:
        return "yes"
    if value is False:
        return "no"
    if value is None:
        return "unknown"
    return str(value)


if __name__ == "__main__":
    raise SystemExit(main())
