# urbackup-axi

Agent-facing CLI and skill for Barnlab UrBackup operations.

Default server:

```text
backup.barnlab.dev
```

The default API URL is `https://backup.barnlab.dev/x`; if `URBACKUP_AXI_SERVER_URL`
points at a server root such as `https://backup.barnlab.dev`, server API commands
append `/x` automatically.

During development with the `uv` toolchain, run commands with:

```bash
uv run -m urbackup_axi doctor
```

Install with:

```bash
uv tool install .
```

If you publish this package, users can install by name:

```bash
uv tool install urbackup-axi
```

Then run:

```bash
urbackup-axi doctor
```

You can also run directly from the source tree with `uv run`:

```bash
uv run urbackup-axi doctor
```

## Examples

Inspect the local client:

```bash
uv run -m urbackup_axi client status
uv run -m urbackup_axi client backupdirs list
```

Preview a mutation:

```bash
uv run -m urbackup_axi client backupdirs add /home --name home --dry-run
uv run -m urbackup_axi client backup start --type incremental --non-blocking --dry-run
```

Check active server errors and list clients:

```bash
uv run -m urbackup_axi server status
uv run -m urbackup_axi server clients
```

## Output formats

Commands emit TOON by default for compact, structured AXI output. Use `--json`
for JSON or `--human` for readable text and tables. Output flags work before or
after the command:

```bash
uv run -m urbackup_axi --json server status
uv run -m urbackup_axi server status --human
```

## Configuration

```text
URBACKUP_AXI_SERVER_URL
URBACKUP_AXI_USERNAME
URBACKUP_AXI_PASSWORD
URBACKUP_AXI_PASSWORD_FILE
URBACKUP_AXI_CLIENT_PASSWORD_FILE
```

Set these in the process environment. Use password files or environment variables. Do not pass secrets as command-line arguments.

For local development, `just` recipes load `.env` explicitly before running the app:

```bash
just doctor
just client status
just server status
just server clients
just test
just check
```
