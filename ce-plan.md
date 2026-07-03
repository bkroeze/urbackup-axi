# ce-plan: UrBackup Agent Interface

## Goal

Build a small agent-facing interface for inspecting and setting up UrBackup backups for the Barnlab homelab, defaulting to `backup.barnlab.dev`.

The first usable version should let an agent:

- Inspect local UrBackup client status.
- List configured backup directories.
- Add/remove backup directories with dry-run support.
- Start local client backups with dry-run support.
- Check connectivity and environment prerequisites.
- Provide a documented path for authenticated server API operations.

## Integration Choice

Use an AXI-style CLI plus an Agent Skill.

Rationale:

- `urbackupclientctl` is available locally and is already the right primitive for per-node client setup.
- Server-wide client discovery, retention, and policy management belong behind the UrBackup server web API, not `urbackupclientctl`.
- A CLI is easy for agents and humans to audit, test, and run manually.
- MCP can wrap the same core later if cross-agent tool discovery or a long-running credential service becomes useful.

## Deliverables

1. `urbackup-axi` Python CLI package.
2. `skills/urbackup/SKILL.md` describing how agents should use it.
3. Default server configuration for `backup.barnlab.dev`.
4. Conservative mutation behavior:
   - Mutating commands support `--dry-run`.
   - Remove/restore/destructive server operations require explicit flags when added.
   - Secrets are read from environment variables or files and never printed.
5. Smoke tests or command-level verification.

## Initial Command Surface

```text
urbackup-axi doctor
urbackup-axi client status
urbackup-axi client backupdirs list [--raw]
urbackup-axi client backupdirs add PATH [--name NAME] [--optional] [--one-filesystem] [--dry-run]
urbackup-axi client backupdirs remove PATH_OR_NAME [--dry-run]
urbackup-axi client backup start --type incremental|full [--non-blocking] [--dry-run]
urbackup-axi server status
urbackup-axi server clients list
```

## Configuration

Defaults:

- Server host: `backup.barnlab.dev`
- Server web URL: `https://backup.barnlab.dev/x`

Environment overrides:

- `URBACKUP_AXI_SERVER_URL`
- `URBACKUP_AXI_USERNAME`
- `URBACKUP_AXI_PASSWORD`
- `URBACKUP_AXI_PASSWORD_FILE`
- `URBACKUP_AXI_CLIENT_PASSWORD_FILE`

## Implementation Phases

### Phase 1: Local Client AXI

- Scaffold a Python package with argparse commands.
- Wrap `urbackupclientctl` safely with subprocess argument arrays.
- Return readable plain text by default and JSON where the underlying command supports it.
- Implement `doctor`, `client status`, `client backupdirs list`, `client backupdirs add`, `client backupdirs remove`, and `client backup start`.
- Match the installed `urbackupclientctl start` surface, which accepts incremental/full and does not expose separate file/image flags on this host.

### Phase 2: Server API Skeleton

- Add a small HTTP client module.
- Read credentials from environment or password file.
- Implement unauthenticated/credential validation scaffolding.
- Leave authenticated server operations explicit and documented until credentials are available.

### Phase 3: Agent Skill

- Document command usage, safety rules, dry-run workflow, and expected environment variables.
- Make `backup.barnlab.dev` the default target.
- Tell agents to inspect before mutating and to avoid printing secrets.

### Phase 4: Verification

- Run `doctor`.
- Run help output checks.
- Run dry-run mutation checks.
- Run non-mutating client list/status commands where the local client allows it.

## Open Questions

- Is the UrBackup server web interface available at `https://backup.barnlab.dev/x`, `http://backup.barnlab.dev:55414/x`, or another URL?
- Should server API credentials be provided through a password file, environment variables, or an OS secret store?
- Which backup directories should be standard across nodes?

## Current Local Findings

- `urbackupclientctl` is installed at `/usr/local/bin/urbackupclientctl`.
- Version output reports `UrBackup Client Controller v2.5.31.0`.
- Local client status is reachable.
- Current configured backup directories on this node:
  - `/home` as `home`
  - `/opt/stacks` as `stacks`
  - `/opt/dockge` as `dockge`
  - `/etc` as `etc`
- A local incremental backup was running during initial verification.
