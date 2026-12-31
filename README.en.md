# agentsphere-cli (`ags`)

[简体中文](README.md) | English

AgentSphere CLI — a command-line tool for managing Huawei Cloud AgentSphere sandboxes.

For complete command documentation, parameter explanations, and workflow examples, see the **[User Guide](docs/user-guide.en.md)**.

## Recommended installation: GitHub install scripts

The repository provides one-command installers. They install the CLI and its dependencies from GitHub and then offer an interactive credential setup.

macOS / Linux (Bash):

```bash
curl -fsSL https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/install.sh | bash
```

Windows (PowerShell):

```powershell
irm https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/install.ps1 | iex
```

Optional environment variables:

- `SKIP_PATCH=1` skips the Huawei E2B SDK patch. The patch is installed by default and is required by data-plane features.
- `SKIP_LOGIN=1` installs only control-plane features, without E2B, code-interpreter, or the patch.
- `NO_CONFIG=1` skips the post-install credential setup.

For example, install only the control-plane features:

```bash
SKIP_LOGIN=1 curl -fsSL https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/install.sh | bash
```

In an interactive terminal, the installer asks for an API Key, region, and data-plane gateway URL. It provides defaults or instructions for obtaining each value and saves the result to the local configuration file. It skips credential setup in a non-interactive environment.

## Uninstall

macOS / Linux:

```bash
curl -fsSL https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/uninstall.sh | bash
```

Windows PowerShell:

```powershell
irm https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/uninstall.ps1 | iex
```

The uninstaller removes the CLI tool and asks whether to remove `~/.agentsphere`, which contains the API Key. Set `NO_CONFIRM=1` to remove the configuration directory without prompting, or `KEEP_CONFIG=1` to keep it.

## Features

- `ags init` — initialize credentials and write `~/.agentsphere/config.toml`.
- `ags config show|set|unset` — manage local configuration.
- `ags region list` — list supported regions and API URLs.
- `ags sandbox list` — list and filter sandbox instances via ListSandboxes.
- `ags sandbox delete` — delete one or more sandbox instances via DeleteSandbox.
- `ags sandbox create` — create a sandbox from a template via CreateSandbox.
- `ags sandbox get` — show sandbox details via ShowSandbox.
- `ags sandbox pause` — pause a sandbox via PauseSandbox.
- `ags sandbox resume` — resume a paused sandbox via ConnectSandboxV2.
- `ags sandbox timeout set|refresh` — set or refresh the lifetime of a running sandbox.
- `ags sandbox exec` — execute a command in a sandbox, with optional live output via the E2B Commands API.
- `ags sandbox file upload|download` — transfer files via the E2B Filesystem API.
- `ags sandbox code run` — run code in a code-interpreter template; requires the `code` extra.
- `ags template list|show|create|build|status|delete|build-delete` — manage templates and build artifacts, including OBS, SFS Turbo, and session storage mounts.
- `ags sandbox login` — open an interactive terminal using the E2B SDK PTY API; requires the `login` extra.
- `ags status` / `ags doctor` — inspect effective local configuration or diagnose dependencies and cloud connectivity.
- `ags schema` — output a machine-readable command and parameter schema.

## Installation and usage

The GitHub install scripts above are recommended for normal use. After installation, run `ags` directly. The legacy command name `agentsphere` remains available as an alias.

The following examples use `uv run` for development from a source checkout:

```bash
git clone https://github.com/bjshenzhongwei/agentsphere-cli.git
cd agentsphere-cli
uv sync

# Install the E2B data-plane dependencies (login/exec/file) and code interpreter (code run)
uv sync --extra login --extra code

# Data-plane access also requires the official Huawei E2B SDK patch (see “Sandbox login” below)

# Initialize credentials (create an API Key in the AgentSphere console)
uv run ags init --api-key <YOUR_API_KEY> --region cn-north-4

# Show effective configuration
uv run ags config show

# List sandboxes
uv run ags sandbox list

# Filter and output JSON
uv run ags sandbox list --state running --template <TEMPLATE_ID> --limit 20 -o json

# Extract the first sandbox ID
uv run ags sandbox list -o json --jq '.Data.Items[0].sandboxID'

# Retrieve all matching pages
uv run ags sandbox list --all -o json

# Preview a deletion without sending a delete request
uv run ags sandbox delete <SANDBOX_ID> --dry-run

# Delete a sandbox; an interactive terminal asks for confirmation
uv run ags sandbox delete <SANDBOX_ID>

# Idempotent batch deletion in a script
uv run ags sandbox delete <SANDBOX_ID1> <SANDBOX_ID2> --yes --ignore-not-found -o json

# Create a sandbox
uv run ags sandbox create --template <TEMPLATE_ID> --timeout 300 --auto-pause

# JSON output with dot-path filtering
uv run ags sandbox create --template <TEMPLATE_ID> -o json --jq '.Data.sandboxID'

# Pause a sandbox; --no-memory saves only the filesystem state
uv run ags sandbox pause <SANDBOX_ID>
uv run ags sandbox pause <SANDBOX_ID> --no-memory

# Resume a paused sandbox with a 600-second lifetime
uv run ags sandbox resume <SANDBOX_ID> --timeout 600

# Inspect details, set a new lifetime, or refresh the lifetime
uv run ags sandbox get <SANDBOX_ID>
uv run ags sandbox timeout set <SANDBOX_ID> --timeout 1800
uv run ags sandbox refresh <SANDBOX_ID> --duration 600

# Execute a shell command; put the remote command after --
uv run ags sandbox exec <SANDBOX_ID> --cwd /workspace -- python app.py
uv run ags sandbox exec <SANDBOX_ID> --stream -o ndjson -- tail -f /tmp/app.log

# Upload and download files; - means local stdin/stdout
uv run ags sandbox file upload <SANDBOX_ID> ./app.py /workspace/app.py
uv run ags sandbox file download <SANDBOX_ID> /workspace/result.json ./result.json

# Run code with a code-interpreter template
uv run ags sandbox code run <SANDBOX_ID> -l python -c "print('hello')"

# Manage templates and asynchronous builds
uv run ags template list
uv run ags template show <TEMPLATE_ID>
uv run ags template create --name demo --from-image <IMAGE> --wait
uv run ags template status <TEMPLATE_ID> <BUILD_ID>

# Local checks and machine-readable command schema
uv run ags status
uv run ags doctor
uv run ags schema

# Open an interactive terminal; configure the data-plane gateway first
uv run ags sandbox login <SANDBOX_ID>
uv run ags sandbox login <SANDBOX_ID> --user root --cwd /app
```

### Sandbox list

`ags sandbox list` maps to Huawei Cloud [ListSandboxes](https://support.huaweicloud.com/api-agentsphere/ListSandboxes.html). It supports these filters and pagination options:

| Option | Description |
| --- | --- |
| `--state running\|paused` | Filter by state. Without this option, the API returns its default range, excluding paused sandboxes in the warm pool. |
| `--template` / `--template-name` | Filter by template ID or template name. |
| `--sandbox-id` / `--name` | Filter by sandbox ID or sandbox name. |
| `--build-id` | Filter by template snapshot ID. |
| `--metadata KEY=VALUE` | Filter by metadata. May be repeated. Keys and values are sent as URL-encoded query parameters. |
| `--started-after RFC3339` | Return sandboxes created at or after the specified time. |
| `--order asc\|desc` | Sort by creation time. |
| `--limit N` | Page size from 1 to 1000; default 20. The parameter is always sent. |
| `--next-token TOKEN` | Continue from the specified pagination token. |
| `--all` | Fetch every page automatically without changing server-side filters. |

JSON output uses the common envelope. `Data.Items` is the sandbox array for the current or accumulated page. A non-null `Data.Pagination.NextToken` means another page is available. With `--all`, `Items` contains every page and `NextToken` is `null`.

### Sandbox deletion

`ags sandbox delete SANDBOX_ID [SANDBOX_ID...]` maps to [DeleteSandbox](https://support.huaweicloud.com/api-agentsphere/DeleteSandbox.html). Deletion is irreversible. Scripts may use `--ignore-not-found` to treat a missing or already terminated sandbox as success.

- An interactive terminal displays the targets and asks for confirmation. `-y` / `--yes` skips the prompt. When standard input is not a terminal, confirmation is skipped automatically.
- `--dry-run` only displays targets. It sends no API request and requires no credentials.
- Duplicate IDs are removed. Batch deletion continues after individual failures and reports `Deleted`, `Failed`, `DeletedIDs`, `NotFoundIDs`, `FailedIDs`, and `Errors` under `Data`.
- If any non-ignored deletion fails, the command prints its result and exits with status `1`.

### Resuming a sandbox

`ags sandbox resume SANDBOX_ID` maps to Huawei Cloud [ConnectSandboxV2](https://support.huaweicloud.com/api-agentsphere/ConnectSandboxV2.html). A paused sandbox resumes running. If it is already running, the API refreshes its lifetime. `--timeout` sets the lifetime after resume in seconds (1–1296000, default 300).

Text output shows the sandbox ID, state, and lifetime. JSON output under `-o json` includes the access tokens returned by the API, and dot-path filters such as `--jq '.Data.sandboxID'` work as usual.

### Advanced template and sandbox operations

`ags template` covers template creation, inspection, deletion, and build creation, status, and deletion. `template create --from-image ...` creates the template and immediately submits a build. `--wait` polls until the build is `ready`; on an `error` status, it reports the server-provided reason. Supply complex build configuration with `--request @build.json`, inline JSON, or `--request -` for standard input. Deleting a template build also deletes sandboxes created from that build.

Template creation and builds expose first-class storage options. OBS uses `--obs-bucket`, `--obs-bucket-path`, `--obs-mount-dir`, and `--obs-read-only`. SFS Turbo uses `--sfs-turbo-id`, `--sfs-share-root`, `--sfs-share-path`, `--sfs-mount-dir`, `--sfs-read-only`, and `--sfs-with-session-credential`. Session storage uses `--session-storage-mount-dir`. SFS Turbo also requires `--network-mode private` with project, VPC, and subnet options. See the [User Guide](docs/user-guide.en.md#template-storage-mounts) for complete examples.

`sandbox timeout set` can extend or shorten a running sandbox's lifetime. `sandbox refresh` can only extend it and is suitable for heartbeat renewal. `sandbox get` returns server-side state, resource limits, lifecycle, network, and storage configuration.

`sandbox exec`, `sandbox file`, and `sandbox code run` use the E2B data-plane protocol. They require a configured data-plane gateway and `agentsphere-e2b-patch`. `exec --stream -o ndjson` emits one JSON event per line for scripts and log collection. The languages supported by `code run` depend on the runtimes installed in the code-interpreter template.

The global `ags --non-interactive` option suppresses delete confirmations. `ags status` does not access the network. `ags doctor` also checks API connectivity unless `--offline` is supplied.

### Sandbox login

`login` uses the E2B SDK PTY API to provide an interactive terminal.

Install the E2B SDK and the official Huawei patch. The patch injects the traffic access token into envd requests; see Huawei Cloud's [Configure the local E2B SDK environment](https://support.huaweicloud.com/sdkreference-agentsphere/agentsphere_05_0001.html).

```bash
uv sync --extra login

# Download and install the official Huawei E2B SDK patch
curl -fLO https://cci-cn-south-4.obs.cn-south-4.myhuaweicloud.com/agentsphere-e2b-patch/agentsphere_e2b_patch-0.2.0-py3-none-any.whl
uv pip install ./agentsphere_e2b_patch-0.2.0-py3-none-any.whl
```

Configure the data-plane URL, which is the public domain of the ingress gateway:

```bash
# Environment variable
export AGENTSPHERE_SANDBOX_URL=https://<GATEWAY_DOMAIN>.huaweicloud-agentnetwork.com

# Save it in local configuration
uv run ags init --api-key <KEY> --region cn-north-4 --sandbox-url https://<GATEWAY_DOMAIN>.huaweicloud-agentnetwork.com

# Pass it for one command
uv run ags sandbox login <SANDBOX_ID> --sandbox-url https://<GATEWAY_DOMAIN>.huaweicloud-agentnetwork.com
```

Find the gateway domain in the AgentSphere console: **Sandbox Templates → Template Details → Network Configuration → Ingress Gateway → Public Domain**. The URL has the form `https://<domain>.huaweicloud-agentnetwork.com` and must belong to the gateway bound to the template. See [Configure the local E2B SDK environment](https://support.huaweicloud.com/sdkreference-agentsphere/agentsphere_05_0001.html). Enter `exit` or press Ctrl+D to leave the terminal. Terminal resizes are synchronized automatically.

#### Known login environment limitations

- Some enterprise security appliances may redirect `*.huaweicloud-agentnetwork.com` requests to a risk warning (HTTP 302). Open the gateway domain once in a browser and accept the warning, or request an allowlist entry.
- PTY output depends on streaming HTTP. Buffering proxies may hide output while the session is connected.
- The image must contain the requested login user (default `root`) and a writable working directory (default `/`). Use `--user` and `--cwd` to override them.

## Credential precedence

Command-line options > configuration file `~/.agentsphere/config.toml` > environment variables. Supported environment variables are `AGENTSPHERE_API_KEY` (with `E2B_API_KEY` as a compatibility fallback), `AGENTSPHERE_API_URL`, `AGENTSPHERE_REGION` (with `E2B_API_URL` as a compatibility fallback for the API URL), and `AGENTSPHERE_SANDBOX_URL` (with `E2B_SANDBOX_URL` as a compatibility fallback).

## Sandbox creation parameters

| Option | Description |
| --- | --- |
| `--template` | Required. Template ID, optionally in `TEMPLATE_ID:BUILD_ID` form. |
| `--timeout` | Initial lifetime in seconds, 1–1296000; default 60. |
| `--auto-pause/--no-auto-pause` | Pause when the timeout expires. The default terminates the sandbox. |
| `--name` | Sandbox name in DNS-label form, up to 56 characters. |
| `--env KEY=VALUE` | Environment variable; repeatable, up to 50 entries. |
| `--metadata KEY=VALUE` | Metadata entry; repeatable, up to 100 entries. |

## Exit codes

- `0` — success.
- `1` — general error, such as an API, network, command-execution, or diagnostics failure.
- `2` — configuration or usage error, including missing credentials, invalid arguments, or missing optional dependencies.

## Testing

```bash
uv run pytest
```

## Alternative installation methods

You can also install from PyPI:

```bash
# Core features
pip install agentsphere-cli
# Or
uv tool install agentsphere-cli

# Install login, exec, file, and code features
pip install "agentsphere-cli[login,code]"

# Run without installing
uvx --from agentsphere-cli ags region list
```

## Releasing

1. Build locally with `uv build`. This creates `dist/*.whl` and `dist/*.tar.gz`.
2. Push a version tag. `.github/workflows/release.yml` runs tests, builds the distributions, publishes to PyPI, and creates a GitHub Release with the artifacts:

   ```bash
   git tag -a vX.Y.Z -m "Release vX.Y.Z"
   git push origin vX.Y.Z
   ```

   Replace `X.Y.Z` with the semantic version being released. PyPI publishing uses Trusted Publishing and does not require a token. Before the first release, configure a pending publisher in [pypi.org](https://pypi.org) under **Account settings → Publishing → Add a new pending publisher**: project name `agentsphere-cli`, your GitHub owner, repository `agentsphere-cli`, workflow `release.yml`, and environment `pypi`. Optionally create a GitHub environment named `pypi` under **Repository Settings → Environments**.
3. As a local publishing fallback:

   ```bash
   uv build
   uv publish --token pypi-xxxx
   ```

   Create the token under PyPI **Account settings → API tokens**.

## License

[MIT](LICENSE)
