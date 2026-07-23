# urbackup-axi

`urbackup-axi` is a Python 3.11+ command-line adapter for operating UrBackup from scripts and software agents. It presents a stable, structured interface over two different UrBackup control planes: the local `urbackupclientctl` executable and the remote UrBackup web API. It uses `python-toon` to provide compact structured output by default.

The module is intentionally thin. Command parsing and output handling live in `cli.py`; immutable process configuration comes from `config.py`; local operations are delegated safely by `clientctl.py`; and remote operations use the authenticated HTTP client in `server_api.py`.

## System context

The installed `urbackup-axi` console script enters `urbackup_axi.cli:main`. The CLI translates agent-friendly subcommands into either a local subprocess invocation or an HTTP form request. It does not implement backup storage, scheduling, or backup policy itself; those remain responsibilities of the installed UrBackup client and UrBackup server.

```mermaid
flowchart LR
    actor[Developer, agent, or automation]
    cli[urbackup-axi CLI]
    env[Process environment<br/>and password files]
    local[Local adapter<br/>clientctl.py]
    remote[Server adapter<br/>server_api.py]
    ctl[urbackupclientctl]
    client[Local UrBackup client]
    api[UrBackup web API]
    server[UrBackup server]

    actor -->|CLI arguments| cli
    env -->|configuration| cli
    cli -->|client commands| local
    local -->|argument vector| ctl
    ctl --> client
    cli -->|server actions| remote
    remote -->|HTTPS POST| api
    api --> server
    ctl -->|stdout, stderr, exit code| local
    api -->|JSON| remote
    local --> cli
    remote --> cli
    cli -->|TOON, JSON, or human output and exit code| actor
```

## Package architecture

```mermaid
flowchart TD
    entry[__main__.py / console entry point]
    cli[cli.py<br/>parsing, dispatch, presentation]
    config[config.py<br/>Config and load_config]
    clientctl[clientctl.py<br/>local process boundary]
    serverapi[server_api.py<br/>remote HTTP boundary]

    entry --> cli
    cli --> config
    cli --> clientctl
    cli --> serverapi

    clientctl --> shutil[stdlib: shutil.which]
    clientctl --> subprocess[stdlib: subprocess.run]
    config --> os[stdlib: os.environ]
    config --> pathlib[stdlib: pathlib.Path]
    serverapi --> urllib[stdlib: urllib.request / parse]
    serverapi --> crypto[stdlib: hashlib / binascii]
    serverapi --> json[stdlib: json]
    cli --> toon[python-toon encoder]
```

| Component | Responsibility | Inputs | Outputs / effects |
| --- | --- | --- | --- |
| `cli.py` | Defines commands, validates CLI choices, builds lower-level arguments, formats results, and maps known errors to exit code `2` | `argv`, `Config` | stdout/stderr and process exit code |
| `Config` / `load_config()` | Resolves server and client credentials and the API endpoint from the process environment | Environment variables and optional server password file | Immutable `Config` value |
| `CommandResult` / `run_clientctl()` | Finds and executes `urbackupclientctl` without a shell | Argument list and optional client password-file path | Captured `CommandResult` |
| `ServerApi` | Handles endpoint normalization, login challenge, session reuse, form encoding, HTTP I/O, and JSON validation | API action, string parameters, credentials | Parsed JSON dictionary |

## Configuration

`load_config()` reads only the process environment. It deliberately does not discover or load a `.env` file. A launcher such as a shell or `just` may load one before starting the process.

| Variable | Purpose | Default / precedence |
| --- | --- | --- |
| `URBACKUP_AXI_SERVER_URL` | UrBackup web API endpoint or server root | `https://backup.barnlab.dev/x`; an empty value also falls back to this default |
| `URBACKUP_AXI_USERNAME` | Server API username | Optional, but required with a password for authenticated CLI actions |
| `URBACKUP_AXI_PASSWORD` | Server API password | Takes precedence over `URBACKUP_AXI_PASSWORD_FILE` |
| `URBACKUP_AXI_PASSWORD_FILE` | File containing the server password | Read, UTF-8 decoded, and stripped only when the direct password is absent; `~` is expanded |
| `URBACKUP_AXI_CLIENT_PASSWORD_FILE` | File passed to the local client | Appended to local commands as `--pw-file PATH` |

Server and client credentials are separate. The server password is read into memory because it participates in the API challenge calculation. The client password remains a file path and is passed to `urbackupclientctl`. A missing or unreadable server password file raises the underlying filesystem exception during configuration loading.

```mermaid
flowchart TD
    start[load_config]
    direct{URBACKUP_AXI_PASSWORD set?}
    useDirect[Use direct server password]
    file{Password-file variable set?}
    read[Expand user path<br/>read UTF-8<br/>strip whitespace]
    none[Server password is None]
    assemble[Construct frozen Config]

    start --> direct
    direct -->|yes| useDirect --> assemble
    direct -->|no| file
    file -->|yes| read --> assemble
    file -->|no| none --> assemble
```

## Local client execution

`clientctl.py` is the process boundary for local operations. `binary_path()` resolves `urbackupclientctl` through `PATH`. `run_clientctl()` raises `ClientCtlError` if it is unavailable, otherwise builds an argument vector and invokes it with `shell=False` behavior through `subprocess.run`. stdout and stderr are captured as text, and a nonzero child exit code is returned rather than raised.

`CommandResult` is a frozen dataclass containing the exact executed argument vector, return code, stdout, and stderr. The CLI's `emit_result()` parses JSON results when possible and emits them in the selected output format while returning the child code. Non-JSON output is wrapped for structured formats and passed through unchanged in human mode. stderr is folded into structured output as an `error` or `warning`; human-mode stderr remains on stderr.

Dry-run mutations do not call `run_clientctl()`. The CLI constructs the prospective command and uses `format_command()` to render it safely for human inspection. `_shell_quote()` is for display: it quotes empty or shell-sensitive arguments and escapes embedded single quotes. It is not used to execute commands.

```mermaid
sequenceDiagram
    participant U as Caller
    participant C as CLI
    participant G as load_config
    participant A as clientctl adapter
    participant P as urbackupclientctl

    U->>C: client status / backup / backupdirs
    C->>G: load_config()
    G-->>C: Config
    alt dry-run mutation
        C->>C: format_command(argument vector)
        C-->>U: formatted command preview, exit 0
    else execute
        C->>A: run_clientctl(args, password_file)
        A->>A: resolve executable on PATH
        alt executable missing
            A-->>C: ClientCtlError
            C-->>U: formatted error, exit 2
        else executable found
            A->>P: subprocess.run(argument vector)
            P-->>A: stdout, stderr, return code
            A-->>C: CommandResult
            C-->>U: selected output format and return code
        end
    end
```

## Server API client

`ServerApi` is a stateful dataclass. Public calls go through `get(action, params)`, although transport uses HTTP `POST`: the action is encoded as the `a` query parameter and request parameters are form encoded in the body. Responses must decode to a JSON object.

The base URL is normalized before each request. A root URL with an empty path or `/` receives `/x`; a URL that already has a non-root path is used unchanged. Consequently, custom deployments must configure the actual web API path when it is not `/x`.

When both username and password are truthy, `get()` invokes `_login()` before requesting the action. Login is lazy and cached per `ServerApi` instance through `_logged_in` and `_session`.

```mermaid
sequenceDiagram
    participant C as CLI
    participant A as ServerApi
    participant S as UrBackup web API

    C->>A: get("status")
    A->>S: POST ?a=login (no session)
    alt anonymous login succeeds
        S-->>A: success + optional session
        A->>A: cache logged-in state
    else challenge required
        S-->>A: success=false
        A->>S: POST ?a=salt, username
        S-->>A: ses, salt, rnd, rounds
        A->>A: calculate challenge response
        A->>S: POST ?a=login<br/>username, password hash, ses
        S-->>A: success + session
        A->>A: cache authenticated session
    end
    A->>S: POST ?a=status, ses
    S-->>A: JSON object
    A-->>C: dict
```

The challenge response follows the server-provided parameters:

1. Compute the binary MD5 digest of `salt + password`.
2. If `pbkdf2_rounds` is positive, derive a SHA-256 PBKDF2 value from that binary digest and the server salt; otherwise use the hexadecimal MD5 digest.
3. Compute the final MD5 hex digest of `rnd + intermediate_hash`.

This logic is protocol compatibility code, not a general password-storage design. Callers should use HTTPS because application-layer hashing does not protect all request and session metadata from transport interception.

`ServerApiError` provides the module's stable error boundary for rejected usernames or passwords, incomplete challenges, network/OS failures, non-JSON responses, and JSON values that are not objects. The CLI catches it and emits a concise error with exit code `2`. HTTP protocol errors are also `OSError` subclasses in `urllib`, so they enter this boundary.

## Command and data flows

| Command | Backend | Operation |
| --- | --- | --- |
| `doctor` | Configuration and local adapter | Checks executable availability/version, server URL, and whether server credentials are configured; emits TOON by default |
| `client status` | Local adapter | Runs `urbackupclientctl status` and normalizes its result to the selected output format |
| `client backup start` | Local adapter | Runs `start --incremental` or `start --full`, optionally non-blocking |
| `client backupdirs list` | Local adapter | Runs `list-backupdirs --raw` for TOON/JSON output or the plain command for human output |
| `client backupdirs add` | Local adapter | Builds `add-backupdir` with path and policy flags; supports dry-run |
| `client backupdirs remove` | Local adapter | Builds `remove-backupdir` selecting by path or name; supports dry-run |
| `server status` | Server adapter | Reports endpoint and credential presence; when credentials are available, requests `status` and reports active storage or database errors |
| `server clients [list]` | Server adapter | Authenticates, requests the server `status` action, and emits the response in the selected output format |

```mermaid
flowchart TD
    input[Parsed CLI command]
    doctor{doctor?}
    family{client or server?}
    config[Load Config]
    local[Build local argument vector]
    mutation{dry-run mutation?}
    preview[Emit formatted command preview]
    execute[Execute urbackupclientctl]
    status{server status?}
    healthcreds{credentials available?}
    health[Fetch and summarize server health]
    creds{credentials available?}
    reject[Emit guidance, exit 2]
    fetch[Authenticate and request status]
    output[Emit backend result]

    input --> doctor
    doctor -->|yes| config --> output
    doctor -->|no| family
    family -->|client| config --> local --> mutation
    mutation -->|yes| preview
    mutation -->|no| execute --> output
    family -->|server| config --> status
    status -->|yes| healthcreds
    healthcreds -->|yes| health --> output
    healthcreds -->|no| output
    status -->|no| creds
    creds -->|no| reject
    creds -->|yes| fetch --> output
```

## State, invariants, and extension points

- `Config` and `CommandResult` are immutable after construction. `ServerApi` is mutable only for its private login/session cache.
- Each CLI invocation creates fresh configuration and API objects; session reuse therefore lasts for multiple `get()` calls on one object, not across processes.
- Local execution never invokes a shell, reducing command-injection risk from paths and names.
- TOON is the default output format. `--json` and `--human` may appear before or after a command because the output options are inherited by each parser level.
- `ServerApi.get()` accepts only string-valued parameters by annotation and expects object-shaped JSON. New actions returning arrays require an explicit contract change.
- To add a local operation, add parser/handler wiring in `cli.py`, build a list of arguments, and route execution through `run_clientctl()` or `maybe_run()`.
- To add a remote operation, create `ServerApi` from `Config`, check whether the action requires credentials, call `get()`, and define how its JSON is presented.
- Keep user-visible errors inside `ClientCtlError` or `ServerApiError` when the CLI should convert them to exit code `2`. Unexpected programming errors intentionally remain visible.

## Testing and maintenance

The test suite verifies configuration precedence and the deliberate absence of implicit `.env` loading, all three output formats, both accepted spellings of the server clients command, server health reporting, the login/session request sequence, challenge hashing, and actionable handling of non-JSON endpoints. Network tests replace `urllib.request.urlopen`; CLI tests replace `ServerApi`, so tests do not require a live UrBackup deployment.

Run the repository checks with:

```bash
just test
just check
```

When changing protocol behavior, add request-level assertions for action, body parameters, and session propagation. When changing configuration, test direct environment values, file fallback, missing values, and precedence. When adding a CLI mutation, cover both execution and dry-run output so the preview remains faithful to the executed argument vector.

## Source references

- [`cli.py`](../src/urbackup_axi/cli.py) — console command surface and orchestration
- [`config.py`](../src/urbackup_axi/config.py) — environment configuration contract
- [`clientctl.py`](../src/urbackup_axi/clientctl.py) — local executable adapter and `CommandResult`
- [`server_api.py`](../src/urbackup_axi/server_api.py) — remote API and authentication protocol
- [`README.md`](../README.md) — installation and operator-oriented examples

This repository currently exposes a single Python module and has no peer module documentation to link. The sections above therefore reference source boundaries directly rather than duplicating documentation from another module file.
