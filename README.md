# urbackup-axi

Agent-facing CLI and skill for Barnlab UrBackup operations.

Default server:

```text
backup.barnlab.dev
```

During development, run commands with:

```bash
PYTHONPATH=src python3 -m urbackup_axi doctor
```

Install locally with:

```bash
python3 -m pip install -e .
```

Then run:

```bash
urbackup-axi doctor
```

## Examples

Inspect the local client:

```bash
PYTHONPATH=src python3 -m urbackup_axi client status
PYTHONPATH=src python3 -m urbackup_axi client backupdirs list
```

Preview a mutation:

```bash
PYTHONPATH=src python3 -m urbackup_axi client backupdirs add /home --name home --dry-run
PYTHONPATH=src python3 -m urbackup_axi client backup start --type incremental --non-blocking --dry-run
```

Check server API configuration:

```bash
PYTHONPATH=src python3 -m urbackup_axi server status
```

## Configuration

```text
URBACKUP_AXI_SERVER_URL
URBACKUP_AXI_USERNAME
URBACKUP_AXI_PASSWORD
URBACKUP_AXI_PASSWORD_FILE
URBACKUP_AXI_CLIENT_PASSWORD_FILE
```

Use password files or environment variables. Do not pass secrets as command-line arguments.

