---
name: urbackup
description: Inspect and configure Barnlab UrBackup clients and server backups through the local urbackup-axi CLI.
---

# UrBackup Barnlab Skill

Use this skill when the user asks to inspect, set up, or operate UrBackup backups for Barnlab systems.

## Default Target

The default UrBackup server is:

```text
backup.barnlab.dev
```

The CLI default API URL is:

```text
https://backup.barnlab.dev/x
```

Override it with `URBACKUP_AXI_SERVER_URL` if the server uses a different scheme,
port, or path. If the value points at a server root, the CLI appends `/x` for
server API calls.

## Primary Tool

Use the local AXI-style CLI:

```bash
python -m urbackup_axi doctor
```

When installed as a package, use:

```bash
urbackup-axi doctor
```

## Safety Rules

- Inspect before mutating.
- Use `--dry-run` before adding/removing backup directories or starting backups unless the user explicitly asked for immediate action.
- Never print passwords, auth keys, or password file contents.
- Prefer password files or environment variables over command-line secrets.
- Do not run restore or destructive retention operations without explicit user confirmation.

## Output Formats

Commands emit TOON by default. Prefer the default for agent calls. Add `--json`
when a consumer requires JSON, or `--human` when presenting output directly to
a person. The format flag can appear before or after the command.

## Common Commands

Check local readiness:

```bash
python -m urbackup_axi doctor
```

Show local client status:

```bash
python -m urbackup_axi client status
```

List local backup directories:

```bash
python -m urbackup_axi client backupdirs list
```

List local backup directories as JSON:

```bash
python -m urbackup_axi client backupdirs list --json
```

Preview adding a backup directory:

```bash
python -m urbackup_axi client backupdirs add /home --name home --dry-run
```

Add a backup directory:

```bash
python -m urbackup_axi client backupdirs add /home --name home
```

Preview starting an incremental backup:

```bash
python -m urbackup_axi client backup start --type incremental --dry-run
```

Check active server health errors:

```bash
python -m urbackup_axi server status
```

List server clients:

```bash
python -m urbackup_axi server clients
python -m urbackup_axi server clients list
```

## Configuration

The CLI reads process environment variables:

```text
URBACKUP_AXI_SERVER_URL
URBACKUP_AXI_USERNAME
URBACKUP_AXI_PASSWORD
URBACKUP_AXI_PASSWORD_FILE
URBACKUP_AXI_CLIENT_PASSWORD_FILE
```

Use `URBACKUP_AXI_CLIENT_PASSWORD_FILE` for `urbackupclientctl --pw-file`.
Use `just` recipes during local development when `.env` loading is desired.
