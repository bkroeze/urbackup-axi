"""Command line interface for urbackup-axi."""

from __future__ import annotations

import argparse
import json
import sys

from urbackup_axi import __version__
from urbackup_axi.clientctl import ClientCtlError, binary_path, format_command, run_clientctl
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
    try:
        return args.func(args)
    except ClientCtlError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ServerApiError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="urbackup-axi")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    doctor = subparsers.add_parser("doctor", help="Check local prerequisites and configuration")
    doctor.set_defaults(func=cmd_doctor)

    client = subparsers.add_parser("client", help="Local UrBackup client operations")
    client_sub = client.add_subparsers(dest="client_command", required=True)

    status = client_sub.add_parser("status", help="Show local backup status")
    status.set_defaults(func=cmd_client_status)

    backup = client_sub.add_parser("backup", help="Start local backups")
    backup_sub = backup.add_subparsers(dest="backup_command", required=True)
    backup_start = backup_sub.add_parser("start", help="Start a local backup")
    backup_start.add_argument(
        "--type",
        choices=sorted(BACKUP_TYPES),
        default="incremental",
        help="Local urbackupclientctl supports incremental/full; file/image scope is controlled by client/server settings.",
    )
    backup_start.add_argument("--non-blocking", action="store_true")
    backup_start.add_argument("--dry-run", action="store_true")
    backup_start.set_defaults(func=cmd_client_backup_start)

    backupdirs = client_sub.add_parser("backupdirs", help="Manage local backup directories")
    backupdirs_sub = backupdirs.add_subparsers(dest="backupdirs_command", required=True)

    backupdirs_list = backupdirs_sub.add_parser("list", help="List local backup directories")
    backupdirs_list.add_argument("--raw", action="store_true", help="Return raw JSON from urbackupclientctl")
    backupdirs_list.set_defaults(func=cmd_backupdirs_list)

    backupdirs_add = backupdirs_sub.add_parser("add", help="Add a local backup directory")
    backupdirs_add.add_argument("path")
    backupdirs_add.add_argument("--name")
    backupdirs_add.add_argument("--optional", action="store_true")
    backupdirs_add.add_argument("--one-filesystem", action="store_true")
    backupdirs_add.add_argument("--require-snapshot", action="store_true")
    backupdirs_add.add_argument("--dry-run", action="store_true")
    backupdirs_add.set_defaults(func=cmd_backupdirs_add)

    backupdirs_remove = backupdirs_sub.add_parser("remove", help="Remove a local backup directory")
    backupdirs_remove.add_argument("path_or_name")
    backupdirs_remove.add_argument("--name", action="store_true", help="Treat PATH_OR_NAME as a backup directory name")
    backupdirs_remove.add_argument("--dry-run", action="store_true")
    backupdirs_remove.set_defaults(func=cmd_backupdirs_remove)

    server = subparsers.add_parser("server", help="UrBackup server API operations")
    server_sub = server.add_subparsers(dest="server_command", required=True)

    server_status = server_sub.add_parser("status", help="Check server API configuration")
    server_status.set_defaults(func=cmd_server_status)

    clients = server_sub.add_parser("clients", help="List server clients")
    clients.set_defaults(func=cmd_server_clients_list)
    clients_sub = clients.add_subparsers(dest="server_clients_command")
    clients_list = clients_sub.add_parser("list", help="List server clients")
    clients_list.set_defaults(func=cmd_server_clients_list)

    return parser


def cmd_doctor(_args: argparse.Namespace) -> int:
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

    print(json.dumps({"ok": all(item["ok"] for item in checks[:2]), "checks": checks}, indent=2))
    return 0 if all(item["ok"] for item in checks[:2]) else 1


def cmd_client_status(_args: argparse.Namespace) -> int:
    cfg = load_config()
    return emit_result(run_clientctl(["status"], password_file=cfg.client_password_file))


def cmd_backupdirs_list(args: argparse.Namespace) -> int:
    cfg = load_config()
    cmd = ["list-backupdirs"]
    if args.raw:
        cmd.append("--raw")
    return emit_result(run_clientctl(cmd, password_file=cfg.client_password_file))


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
    return maybe_run(cmd, args.dry_run, cfg.client_password_file)


def cmd_backupdirs_remove(args: argparse.Namespace) -> int:
    cfg = load_config()
    selector = "--name" if args.name else "--path"
    cmd = ["remove-backupdir", selector, args.path_or_name]
    return maybe_run(cmd, args.dry_run, cfg.client_password_file)


def cmd_client_backup_start(args: argparse.Namespace) -> int:
    cfg = load_config()
    cmd = ["start", BACKUP_TYPES[args.type]]
    if args.non_blocking:
        cmd.append("--non-blocking")
    return maybe_run(cmd, args.dry_run, cfg.client_password_file)


def cmd_server_status(_args: argparse.Namespace) -> int:
    cfg = load_config()
    api = ServerApi(cfg.server_url, cfg.username, cfg.password)
    print(json.dumps({
        "server_url": cfg.server_url,
        "credentials_configured": api.credentials_available(),
        "note": "Authenticated server actions will be enabled after validating the UrBackup API endpoint and credentials.",
    }, indent=2))
    return 0


def cmd_server_clients_list(_args: argparse.Namespace) -> int:
    cfg = load_config()
    api = ServerApi(cfg.server_url, cfg.username, cfg.password)
    if not api.credentials_available():
        print("error: set URBACKUP_AXI_USERNAME and URBACKUP_AXI_PASSWORD or URBACKUP_AXI_PASSWORD_FILE", file=sys.stderr)
        return 2
    data = api.get("status")
    print(json.dumps(data, indent=2, sort_keys=True))
    return 0


def maybe_run(cmd: list[str], dry_run: bool, password_file: str | None) -> int:
    if dry_run:
        full = ["urbackupclientctl", *cmd]
        if password_file:
            full.extend(["--pw-file", password_file])
        print(json.dumps({"dry_run": True, "command": format_command(full)}, indent=2))
        return 0
    return emit_result(run_clientctl(cmd, password_file=password_file))


def emit_result(result) -> int:
    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
