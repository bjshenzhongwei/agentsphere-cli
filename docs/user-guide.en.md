# AgentSphere CLI (`ags`) User Guide

[简体中文](user-guide.md) | English

This guide is for end users of Huawei Cloud AgentSphere sandboxes and covers every public `ags` command. The Quick Start completes a full flow from template build through sandbox use and cleanup. See Command Reference for the full option-by-option examples.

The command examples are identical in both language versions. Command help and runtime messages currently use Chinese.

## 1. Conventions

- Angle-bracketed names such as `<SANDBOX_ID>` are placeholders to replace.
- Examples use Bash. In PowerShell, adapt variables, redirection, and pipelines to PowerShell syntax. Use `\` for line continuation in Bash or put a command on one line.
- Text output is intended for people. JSON output is intended for scripts. `--jq` supports a small built-in dot-path syntax; it is not the full third-party `jq` language.
- Sandbox deletion and build deletion are irreversible. Use `-y` or `--non-interactive` explicitly in scripts.
- Add `--help` to any command, for example `ags sandbox create --help`, to inspect its options.

Common placeholders:

| Placeholder | Meaning | Example |
| --- | --- | --- |
| `<YOUR_API_KEY>` | API Key created in the AgentSphere console | `ak-xxxxxxxx` |
| `<TEMPLATE_ID>` | Unique template ID | `tpl-123456` |
| `<BUILD_ID>` | Unique template build/snapshot ID | `build-123456` |
| `<SANDBOX_ID>` | Running or paused sandbox ID | `sbx-123456` |
| `<REGION>` | Huawei Cloud region | `cn-north-4` |
| `<IMAGE>` | Pullable container image | `swr.cn-north-4.myhuaweicloud.com/team/demo:1.0` |

## 2. Installation

### 2.1 Recommended installation

macOS or Linux:

```bash
curl -fsSL https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/install.sh | bash
```

Windows PowerShell:

```powershell
irm https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/install.ps1 | iex
```

By default, the installer includes the `login` and `code` extras and the official Huawei E2B SDK patch. This provides templates, lifecycle operations, shell execution, file transfer, code execution, and interactive terminal access.

Install control-plane features only:

```bash
SKIP_LOGIN=1 curl -fsSL https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/install.sh | bash
```

### 2.2 Install from PyPI

```bash
# Control-plane commands only
pip install agentsphere-cli

# Include login, exec, file, and code features
pip install "agentsphere-cli[login,code]"
```

Install from a source checkout:

```bash
git clone https://github.com/bjshenzhongwei/agentsphere-cli.git
cd agentsphere-cli
uv sync --extra login --extra code
```

`login`, `exec`, `file`, and `code run` access the sandbox through the data plane. Before using them:

1. Install `agentsphere-e2b-patch`. See [Sandbox login](../README.en.md#sandbox-login) for the installation commands.
2. In the AgentSphere console, open a template and find the ingress gateway public domain under **Network Configuration**.
3. Configure that domain as `sandbox_url`, for example `https://<DOMAIN>.huaweicloud-agentnetwork.com`.
4. Run `ags doctor` and confirm that `E2BPython`, `AgentSphereE2BPatch`, and `SandboxGateway` pass.

## 3. Quick start

The following Bash example creates a template named `demo` and uses it to create a sandbox. Create an API Key under **API Key Management** in the [AgentSphere console](https://console.huaweicloud.com/agentsphere) first.

### 3.1 Initialize and check the environment

```bash
ags init \
  --api-key "<YOUR_API_KEY>" \
  --region cn-north-4 \
  --sandbox-url "https://<GATEWAY_DOMAIN>.huaweicloud-agentnetwork.com"

ags status
ags doctor
```

Configuration is saved to `~/.agentsphere/config.toml`. `ags doctor` checks local configuration, data-plane dependencies, and API connectivity.

### 3.2 Create and build a template

```bash
ags template create \
  --name demo \
  --from-image "<IMAGE>" \
  --start-cmd "python3 -m http.server 8080" \
  --ready-cmd "python3 -c \"import socket; socket.create_connection(('127.0.0.1', 8080)).close()\"" \
  --wait
```

The command creates the template, starts its default build, and waits for readiness. The result contains `templateID` and `buildID`.

To save the ID:

```bash
TEMPLATE_ID=$(ags template create \
  --name demo \
  --from-image "<IMAGE>" \
  --wait \
  -o json \
  --jq '.Data.templateID')
```

### 3.3 Create a sandbox

```bash
SANDBOX_ID=$(ags sandbox create \
  --template "$TEMPLATE_ID" \
  --name demo-sandbox \
  --timeout 1800 \
  --auto-pause \
  -o json \
  --jq '.Data.sandboxID')
```

The command prints only `<SANDBOX_ID>`. To inspect the full response, including access tokens and gateway information, omit `--jq`:

```bash
ags sandbox create --template "$TEMPLATE_ID" -o json
```

### 3.4 Use the sandbox

```bash
# Inspect details
ags sandbox get "$SANDBOX_ID"

# Execute a command
ags sandbox exec "$SANDBOX_ID" --cwd /workspace -- python app.py

# Upload and download files
ags sandbox file upload "$SANDBOX_ID" ./app.py /workspace/app.py
ags sandbox file download "$SANDBOX_ID" /workspace/result.json ./result.json

# Open an interactive terminal; enter exit or press Ctrl+D to leave
ags sandbox login "$SANDBOX_ID"
```

### 3.5 Pause, resume, and clean up

```bash
ags sandbox pause "$SANDBOX_ID"
ags sandbox resume "$SANDBOX_ID" --timeout 600

ags sandbox delete "$SANDBOX_ID" --yes
ags template delete "$TEMPLATE_ID" --yes
```

Deleting a template build also deletes sandboxes created from that build. Confirm that the resources are no longer needed before cleanup.

## 4. General behavior

### 4.1 Configuration precedence

Command-line options > configuration file > environment variables.

| Setting | Environment variables | Purpose |
| --- | --- | --- |
| `api_key` | `AGENTSPHERE_API_KEY`, `E2B_API_KEY` | Control-plane and E2B SDK authentication |
| `region` | `AGENTSPHERE_REGION` | Derive the AgentSphere API URL |
| `api_url` | `AGENTSPHERE_API_URL`, `E2B_API_URL` | Explicit AgentSphere API URL |
| `sandbox_url` | `AGENTSPHERE_SANDBOX_URL`, `E2B_SANDBOX_URL` | Data-plane ingress gateway URL |

Most sandbox and template commands accept one-off `--api-key`, `--api-url`, and `--region` options. Data-plane commands also accept `--sandbox-url`.

### 4.2 Output formats

Text output:

```bash
ags sandbox list
```

Commands that offer output selection normally accept `-o` / `--output` with `text` or `json`. `sandbox exec` and `sandbox code run` also accept `ndjson`. JSON output uses a common envelope:

```bash
ags sandbox list -o json
```

```json
{
  "Meta": {
    "Command": "ags sandbox list",
    "Version": "0.2.1",
    "Channel": "stable"
  },
  "Warnings": [],
  "Data": {}
}
```

Extract a field:

```bash
ags sandbox list -o json --jq '.Data.Items[0].sandboxID'
```

`--jq` supports dot paths and array indexes such as `Data.Items[0].sandboxID`. Use Python, PowerShell, or another JSON tool for complex filtering.

`sandbox exec` and `sandbox code run` support NDJSON. Each line is a standalone JSON object:

```bash
ags sandbox exec "$SANDBOX_ID" --stream -o ndjson -- tail -f /var/log/app.log
```

### 4.3 Exit codes

| Exit code | Meaning |
| --- | --- |
| `0` | Success |
| `1` | Cloud API, network, remote command, or diagnostics failure |
| `2` | Invalid argument, configuration, or missing dependency |

## 5. Command reference

### 5.1 Global help and version

Show top-level help:

```bash
ags --help
```

Show command-group help:

```bash
ags config --help
ags region --help
ags sandbox --help
ags template --help
```

Show sandbox subgroups:

```bash
ags sandbox code --help
ags sandbox file --help
ags sandbox timeout --help
```

Show the version:

```bash
ags --version
```

Disable interactive confirmations:

```bash
ags --non-interactive sandbox delete "$SANDBOX_ID"
```

### 5.2 Initialize: `ags init`

Initialize with a region:

```bash
ags init --api-key "<YOUR_API_KEY>" --region cn-north-4
```

Also configure the data-plane gateway:

```bash
ags init \
  --api-key "<YOUR_API_KEY>" \
  --region cn-north-4 \
  --sandbox-url "https://<GATEWAY_DOMAIN>.huaweicloud-agentnetwork.com"
```

Use a custom API URL:

```bash
ags init \
  --api-key "<YOUR_API_KEY>" \
  --api-url https://agentsandbox.example.com
```

Replace an existing configuration and emit JSON:

```bash
ags init --api-key "<YOUR_API_KEY>" --region cn-north-4 --force -o json
```

### 5.3 Local configuration

#### `ags config show`

Show effective configuration:

```bash
ags config show
```

Show JSON. The API Key remains masked:

```bash
ags config show -o json
```

#### `ags config set`

Set the region:

```bash
ags config set region cn-north-4
```

Set the data-plane gateway:

```bash
ags config set sandbox_url "https://<GATEWAY_DOMAIN>.huaweicloud-agentnetwork.com"
```

Replace the API Key:

```bash
ags config set api_key "<NEW_API_KEY>"
```

Set a custom API URL:

```bash
ags config set api_url https://agentsandbox.example.com
```

#### `ags config unset`

Remove a custom API URL:

```bash
ags config unset api_url
```

Remove the data-plane gateway:

```bash
ags config unset sandbox_url
```

### 5.4 Region list: `ags region list`

List regions as text:

```bash
ags region list
```

List regions as JSON:

```bash
ags region list -o json
```

Extract the API URL of the second listed region, currently Beijing Four:

```bash
ags region list -o json --jq '.Data[1].api_url'
```

Save the complete JSON and filter it in a script when selecting by region ID.

### 5.5 Configuration status: `ags status`

Show effective local state without accessing the cloud:

```bash
ags status
```

Output JSON:

```bash
ags status -o json
```

Check whether an API Key is configured:

```bash
ags status -o json --jq '.Data.apiKey.present'
```

### 5.6 Environment diagnostics: `ags doctor`

Check configuration, dependencies, and AgentSphere API connectivity:

```bash
ags doctor
```

Run local checks only:

```bash
ags doctor --offline
```

Emit JSON for CI:

```bash
ags doctor -o json
```

### 5.7 Command schema: `ags schema`

Output every command, parameter, required flag, and help string:

```bash
ags schema
```

Save it:

```bash
ags schema > ags-schema.json
```

## 6. Template commands: `ags template`

A template defines an image, resource limits, networking, storage, and startup configuration. A completed build has a build ID. Sandbox creation can reference the template ID or `TEMPLATE_ID:BUILD_ID` to select a snapshot.

### 6.1 List templates: `ags template list`

List templates:

```bash
ags template list
```

Filter by labels:

```bash
ags template list --label env=dev --label owner=team-a
```

Fetch all pages as JSON:

```bash
ags template list --all -o json
```

Limit the page size and continue with a token:

```bash
ags template list --limit 20
ags template list --limit 20 --next-token "<NEXT_TOKEN>"
```

Extract the first template ID:

```bash
ags template list -o json --jq '.Data.Items[0].templateID'
```

### 6.2 Show a template: `ags template show`

Show details, resource limits, gateway, and builds:

```bash
ags template show "<TEMPLATE_ID>"
```

Show full JSON:

```bash
ags template show "<TEMPLATE_ID>" -o json
```

Extract the description:

```bash
ags template show "<TEMPLATE_ID>" -o json --jq '.Data.description'
```

### 6.3 Create a template: `ags template create`

Create metadata only without starting a build:

```bash
ags template create \
  --name demo \
  --description "Demo template" \
  --tag smoke-test \
  --label env=dev \
  --no-build
```

Specify CPU, memory, and gateway:

```bash
ags template create \
  --name demo \
  --cpu-count 2 \
  --memory-mb 8192 \
  --gateway-id "<GATEWAY_ID>"
```

Create and immediately build, waiting for completion:

```bash
ags template create \
  --name demo \
  --from-image "<IMAGE>" \
  --start-cmd "python3 -m http.server 8080" \
  --ready-cmd "python3 -c \"import socket; socket.create_connection(('127.0.0.1', 8080)).close()\"" \
  --wait
```

Use a complete build request file for advanced network, storage, probe, or other settings:

```bash
ags template create \
  --name demo \
  --request @build-request.json \
  --wait
```

Read the build request from standard input:

```bash
cat build-request.json | ags template create --name demo --request -
```

Adjust polling and return the completed build as JSON:

```bash
ags template create \
  --name demo \
  --from-image "<IMAGE>" \
  --wait \
  --poll-interval 5 \
  --wait-timeout 1800 \
  -o json
```

Fields inside `--request` use the AgentSphere StartTemplateBuild request format:

```json
{
  "fromImage": "swr.example.com/team/demo:1.0",
  "startCmd": "python3 -m http.server 8080",
  "readyCmd": "python3 -c \"import socket; socket.create_connection(('127.0.0.1', 8080)).close()\"",
  "envVars": {
    "APP_ENV": "production"
  }
}
```

#### Template storage mounts

Both `template create` and `template build` support OBS, SFS Turbo, and session storage through dedicated options. You do not need to encode mount configuration in a JSON string.

Mount an OBS bucket read-only:

```bash
ags template create \
  --name stored-template \
  --from-image "<IMAGE>" \
  --obs-bucket my-obs-bucket \
  --obs-bucket-path /datasets \
  --obs-mount-dir /mnt/data \
  --obs-read-only
```

OBS options:

| Option | Required | Description |
| --- | --- | --- |
| `--obs-bucket` | Yes | OBS bucket name |
| `--obs-bucket-path` | No | Path inside the bucket; the server default is `/` |
| `--obs-mount-dir` | Yes | Mount directory inside the sandbox; must be an absolute Linux path |
| `--obs-read-only` | No | Mount read-only; omit the flag for read/write access |

Mount SFS Turbo. SFS Turbo requires private networking and a target project, VPC, and subnet:

```bash
ags template create \
  --name shared-template \
  --from-image "<IMAGE>" \
  --sfs-turbo-id "<SFS_TURBO_ID>" \
  --sfs-share-root /share \
  --sfs-share-path /project \
  --sfs-mount-dir /mnt/shared \
  --sfs-read-only \
  --sfs-with-session-credential \
  --network-mode private \
  --target-project-id "<PROJECT_ID>" \
  --target-vpc-id "<VPC_ID>" \
  --target-subnet-id "<SUBNET_ID>" \
  --target-security-group-id "<SECURITY_GROUP_ID>"
```

SFS Turbo options:

| Option | Required | Description |
| --- | --- | --- |
| `--sfs-turbo-id` | Yes | SFS Turbo file system ID |
| `--sfs-share-root` | No | SFS Turbo share root |
| `--sfs-share-path` | No | Share path to access |
| `--sfs-mount-dir` | Yes | Mount directory inside the sandbox; must be an absolute Linux path |
| `--sfs-read-only` | No | Mount read-only; omit the flag for read/write access |
| `--sfs-with-session-credential` | No | Include a session credential for the mount |

Configure OBS, SFS Turbo, and session storage together:

```bash
ags template create \
  --name all-storage-template \
  --from-image "<IMAGE>" \
  --obs-bucket my-obs-bucket \
  --obs-bucket-path /input \
  --obs-mount-dir /mnt/input \
  --obs-read-only \
  --sfs-turbo-id "<SFS_TURBO_ID>" \
  --sfs-share-path /project \
  --sfs-mount-dir /mnt/project \
  --session-storage-mount-dir /workspace/session \
  --network-mode private \
  --target-project-id "<PROJECT_ID>" \
  --target-vpc-id "<VPC_ID>" \
  --target-subnet-id "<SUBNET_ID>"
```

`--session-storage-mount-dir` sets the mount directory for session storage and must be an absolute Linux path. With `--network-mode public`, target project, VPC, subnet, and security-group options are not allowed. With `private`, project, VPC, and subnet are required; security groups are optional and `--target-security-group-id` may be repeated.

The same storage options work with `ags template build TEMPLATE_ID BUILD_ID ...`. The CLI validates required fields, absolute paths, mount limits, and the relationship between SFS Turbo and private networking before calling the API.

### 6.4 Start a build: `ags template build`

Start a basic build for an existing template and build ID:

```bash
ags template build "<TEMPLATE_ID>" "<BUILD_ID>" --from-image "<IMAGE>"
```

Set startup and readiness commands and wait:

```bash
ags template build "<TEMPLATE_ID>" "<BUILD_ID>" \
  --from-image "<IMAGE>" \
  --start-cmd "python3 app.py" \
  --ready-cmd "curl -fsS http://localhost:8080/health" \
  --build-type cold-start \
  --wait
```

Use an advanced request file:

```bash
ags template build "<TEMPLATE_ID>" "<BUILD_ID>" --request @build-request.json --wait
```

If a build fails, `--wait` reports the server-provided failure reason.

### 6.5 Build status and logs: `ags template status`

Show status:

```bash
ags template status "<TEMPLATE_ID>" "<BUILD_ID>"
```

Show status, log entries, and failure reason as JSON:

```bash
ags template status "<TEMPLATE_ID>" "<BUILD_ID>" -o json
```

Extract the status:

```bash
ags template status "<TEMPLATE_ID>" "<BUILD_ID>" -o json --jq '.Data.status'
```

### 6.6 Delete a template: `ags template delete`

Delete with interactive confirmation:

```bash
ags template delete "<TEMPLATE_ID>"
```

Skip confirmation in a script:

```bash
ags template delete "<TEMPLATE_ID>" --yes -o json
```

### 6.7 Delete a build: `ags template build-delete`

Delete with interactive confirmation:

```bash
ags template build-delete "<TEMPLATE_ID>" "<BUILD_ID>"
```

Delete without confirmation:

```bash
ags template build-delete "<TEMPLATE_ID>" "<BUILD_ID>" --yes -o json
```

Deleting a build also deletes sandboxes created from it. Sandboxes created from other builds of the same template are unaffected.

## 7. Sandbox commands: `ags sandbox`

### 7.1 Create a sandbox: `ags sandbox create`

Create from a template:

```bash
ags sandbox create --template "<TEMPLATE_ID>"
```

Set name, lifetime, auto-pause, environment variables, and metadata:

```bash
ags sandbox create \
  --template "<TEMPLATE_ID>" \
  --name demo-sandbox \
  --timeout 1800 \
  --auto-pause \
  --env APP_ENV=dev \
  --env LOG_LEVEL=debug \
  --metadata owner=team-a \
  --metadata project=demo
```

Create from a template snapshot:

```bash
ags sandbox create --template "<TEMPLATE_ID>:<BUILD_ID>"
```

Terminate after the timeout:

```bash
ags sandbox create --template "<TEMPLATE_ID>" --timeout 300 --no-auto-pause
```

Extract only the new sandbox ID:

```bash
SANDBOX_ID=$(ags sandbox create --template "<TEMPLATE_ID>" -o json --jq '.Data.sandboxID')
```

Access tokens are returned once at creation. Save them securely, or pass JSON output directly to the program that needs them.

### 7.2 List sandboxes: `ags sandbox list`

List sandboxes:

```bash
ags sandbox list
```

List running sandboxes only:

```bash
ags sandbox list --state running
```

Filter by template, name, and metadata:

```bash
ags sandbox list \
  --template "<TEMPLATE_ID>" \
  --template-name demo \
  --build-id "<BUILD_ID>" \
  --sandbox-id "<SANDBOX_ID>" \
  --name demo-sandbox \
  --metadata owner=team-a
```

Each `--metadata KEY=VALUE` is sent as a query condition. Keys and values are URL-encoded, and the same key cannot be supplied twice.

Filter by start time, sort, and limit:

```bash
ags sandbox list \
  --started-after 2026-12-01T00:00:00Z \
  --order desc \
  --limit 50
```

Fetch all pages as JSON:

```bash
ags sandbox list --all -o json
```

Continue manually:

```bash
ags sandbox list --limit 20 --next-token "<NEXT_TOKEN>"
```

Output the complete sandbox array:

```bash
ags sandbox list --all -o json --jq '.Data.Items'
```

`--jq` supports one dot path, so the command above returns the array itself. Save the full JSON and use a script for per-item processing.

### 7.3 Show sandbox details: `ags sandbox get`

Text summary:

```bash
ags sandbox get "<SANDBOX_ID>"
```

JSON with resource limits, lifecycle, storage, and network details:

```bash
ags sandbox get "<SANDBOX_ID>" -o json
```

Extract the state:

```bash
ags sandbox get "<SANDBOX_ID>" -o json --jq '.Data.state'
```

### 7.4 Execute a command: `ags sandbox exec`

Run a command:

```bash
ags sandbox exec "<SANDBOX_ID>" -- ls -la
```

Set user, working directory, environment, and timeout:

```bash
ags sandbox exec "<SANDBOX_ID>" \
  --user root \
  --cwd /workspace \
  --env APP_ENV=dev \
  --env FEATURE_X=1 \
  --timeout 120 \
  -- python app.py
```

Run a command that needs shell syntax:

```bash
ags sandbox exec "<SANDBOX_ID>" -- bash -lc 'echo "$APP_ENV"; tail -n 20 /tmp/app.log'
```

Return stdout, stderr, and exit code as JSON:

```bash
ags sandbox exec "<SANDBOX_ID>" -o json -- printenv
```

Stream output as text:

```bash
ags sandbox exec "<SANDBOX_ID>" --stream -- tail -f /tmp/app.log
```

Stream NDJSON events:

```bash
ags sandbox exec "<SANDBOX_ID>" --stream -o ndjson -- bash -lc 'echo start; sleep 1; echo done'
```

Put the remote command after `--` so options such as `--cwd` and `-c` are not parsed by `ags`. If the remote command exits non-zero, `ags` emits the result and then exits with status `1`.

### 7.5 Upload a file: `ags sandbox file upload`

Upload a local file:

```bash
ags sandbox file upload "<SANDBOX_ID>" ./app.py /workspace/app.py
```

Return path and byte count as JSON:

```bash
ags sandbox file upload "<SANDBOX_ID>" ./data.csv /tmp/data.csv -o json
```

Use a specific filesystem user:

```bash
ags sandbox file upload "<SANDBOX_ID>" ./app.py /workspace/app.py --user root
```

Upload binary data from standard input:

```bash
cat archive.tar.gz | ags sandbox file upload "<SANDBOX_ID>" - /tmp/archive.tar.gz
```

### 7.6 Download a file: `ags sandbox file download`

Download to a local file:

```bash
ags sandbox file download "<SANDBOX_ID>" /workspace/result.json ./result.json
```

Return the byte count as JSON:

```bash
ags sandbox file download "<SANDBOX_ID>" /workspace/result.json ./result.json -o json
```

Download to standard output:

```bash
ags sandbox file download "<SANDBOX_ID>" /tmp/report.txt - > report.txt
```

Download binary data:

```bash
ags sandbox file download "<SANDBOX_ID>" /tmp/result.bin ./result.bin
```

Do not combine standard-output download with `-o json` or `--jq`; text output would corrupt the binary stream.

### 7.7 Run code: `ags sandbox code run`

Run Python:

```bash
ags sandbox code run "<SANDBOX_ID>" --language python --code 'print(1 + 2)'
```

Run code from a file:

```bash
ags sandbox code run "<SANDBOX_ID>" --language python --file ./analysis.py
```

Set language, environment, and timeout:

```bash
ags sandbox code run "<SANDBOX_ID>" \
  -l python \
  -f ./app.py \
  --env DATA_PATH=/mnt/data \
  --timeout 300
```

Return logs, results, errors, and execution metadata as JSON:

```bash
ags sandbox code run "<SANDBOX_ID>" -l python -c 'print(42)' -o json
```

Stream NDJSON:

```bash
ags sandbox code run "<SANDBOX_ID>" -l python -f ./long_task.py --stream -o ndjson
```

`code run` requires a code-interpreter template and the `code` extra. Supported languages depend on interpreters installed in the template. The CLI does not install language runtimes.

### 7.8 Open an interactive terminal: `ags sandbox login`

Log in with the defaults:

```bash
ags sandbox login "<SANDBOX_ID>"
```

Set user and initial directory:

```bash
ags sandbox login "<SANDBOX_ID>" --user root --cwd /workspace
```

Specify the data-plane gateway for this command:

```bash
ags sandbox login "<SANDBOX_ID>" \
  --sandbox-url "https://<GATEWAY_DOMAIN>.huaweicloud-agentnetwork.com"
```

Enter `exit` or press Ctrl+D to leave. Terminal size changes are synchronized automatically.

### 7.9 Pause a sandbox: `ags sandbox pause`

Pause while saving filesystem and memory state:

```bash
ags sandbox pause "<SANDBOX_ID>"
```

Save filesystem state only:

```bash
ags sandbox pause "<SANDBOX_ID>" --no-memory
```

Explicitly save memory and emit JSON:

```bash
ags sandbox pause "<SANDBOX_ID>" --memory -o json
```

### 7.10 Resume a sandbox: `ags sandbox resume`

Resume with the default 300-second lifetime:

```bash
ags sandbox resume "<SANDBOX_ID>"
```

Resume with a 1800-second lifetime:

```bash
ags sandbox resume "<SANDBOX_ID>" --timeout 1800
```

Return the post-resume access tokens as JSON:

```bash
ags sandbox resume "<SANDBOX_ID>" -o json
```

If the instance is already running, the command refreshes its lifetime. Store the returned tokens securely after a successful resume.

### 7.11 Set the lifetime: `ags sandbox timeout set`

Set a running sandbox lifetime to 1800 seconds:

```bash
ags sandbox timeout set "<SANDBOX_ID>" --timeout 1800
```

Shorten it to 600 seconds:

```bash
ags sandbox timeout set "<SANDBOX_ID>" --timeout 600
```

Return JSON:

```bash
ags sandbox timeout set "<SANDBOX_ID>" --timeout 1800 -o json
```

This command applies to running sandboxes and can extend or shorten the lifetime.

### 7.12 Refresh the lifetime: `ags sandbox refresh`

Use this as a heartbeat to extend by 600 seconds:

```bash
ags sandbox refresh "<SANDBOX_ID>" --duration 600
```

Use the server default:

```bash
ags sandbox refresh "<SANDBOX_ID>"
```

Return JSON:

```bash
ags sandbox refresh "<SANDBOX_ID>" --duration 600 -o json
```

`refresh` only extends and cannot shorten a lifetime. `--duration` accepts 0–3600 seconds. Use `sandbox timeout set` to shorten the lifetime.

### 7.13 Delete sandboxes: `ags sandbox delete`

Delete one sandbox with confirmation:

```bash
ags sandbox delete "<SANDBOX_ID>"
```

Delete without confirmation:

```bash
ags sandbox delete "<SANDBOX_ID>" --yes
```

Batch-delete with automatic ID deduplication:

```bash
ags sandbox delete "<SANDBOX_ID1>" "<SANDBOX_ID2>" --yes
```

Preview without calling the delete API:

```bash
ags sandbox delete "<SANDBOX_ID1>" "<SANDBOX_ID2>" --dry-run
```

Batch-delete and return a JSON summary:

```bash
ags sandbox delete "<SANDBOX_ID1>" "<SANDBOX_ID2>" --yes -o json
```

Treat HTTP 404 as success for repeatable cleanup:

```bash
ags sandbox delete "<SANDBOX_ID>" --yes --ignore-not-found
```

When standard input is not a terminal, no confirmation is requested. CI and scripts should still pass `--yes` explicitly. If any non-ignored deletion fails, the command emits its result and exits with status `1`.

## 8. Common workflows

### 8.1 Create and automatically clean up a task sandbox

```bash
set -euo pipefail

SANDBOX_ID=$(ags sandbox create --template "<TEMPLATE_ID>" --timeout 600 -o json --jq '.Data.sandboxID')
trap 'ags sandbox delete "$SANDBOX_ID" --yes >/dev/null 2>&1 || true' EXIT

ags sandbox file upload "$SANDBOX_ID" ./job.py /workspace/job.py
ags sandbox exec "$SANDBOX_ID" --cwd /workspace -- python job.py
ags sandbox file download "$SANDBOX_ID" /workspace/result.json ./result.json
```

### 8.2 Pause and resume across sessions

```bash
ags sandbox pause "$SANDBOX_ID" --no-memory
ags sandbox get "$SANDBOX_ID" -o json --jq '.Data.state'
ags sandbox resume "$SANDBOX_ID" --timeout 1800
ags sandbox get "$SANDBOX_ID" -o json --jq '.Data.state'
```

The same sandbox ID is reused after pause and resume. After a successful resume, its state is `running`.

### 8.3 Batch cleanup

Preview first:

```bash
ags sandbox delete "<SANDBOX_ID1>" "<SANDBOX_ID2>" --dry-run
```

Then delete:

```bash
ags sandbox delete "<SANDBOX_ID1>" "<SANDBOX_ID2>" \
  --yes \
  --ignore-not-found \
  -o json
```

### 8.4 Diagnose an environment in CI

```bash
ags status -o json
ags doctor -o json
ags sandbox list --limit 1 -o json
```

If `doctor` or the cloud request fails, the command exits non-zero and can be used as a CI gate.

## 9. Troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Missing API Key | Not configured or environment variables not effective | Run `ags init` or `ags config set api_key <KEY>` |
| Missing API URL | No region or `api_url` configured | Set `region` or `api_url`, then run `ags status` |
| `login/exec/file/code` reports missing data-plane URL | Ingress gateway public domain not configured | Set `sandbox_url` to the gateway bound to the template |
| Data plane returns `401 invalid traffic access token` | Patch not installed or not active | Install the patch as described in the README, restart the Python environment, and run `ags doctor` |
| Missing `agentsphere-e2b-patch` | Current environment does not include the patch | Install the official patch. Control-plane commands can run without it |
| `code run` reports a missing dependency | `code` extra not installed | Run `uv sync --extra code` or reinstall `agentsphere-cli[login,code]` |
| Template status is `error` | Image, command, network, or probe configuration failed | Run `ags template status <TEMPLATE_ID> <BUILD_ID>` to inspect the reason |
| Template wait times out | Build exceeds `--wait-timeout` | Increase `--wait-timeout`, or remove `--wait` and query later |
| State is not running after `resume` | Resume failed or quota is unavailable | Run `ags sandbox get` and inspect `errorMessage`, quota, and gateway state |
| `refresh` appears not to extend the lifetime | The requested extension does not exceed the current remaining lifetime | This is normal server behavior. Use `sandbox timeout set` for precise control |
| Delete returns `409` | A build is still referenced by policy or the resource is in a conflicting state | Resolve the reference or retry later. Do not loop on deletion |
| `--jq` reports an unsupported expression | Only dot paths and array indexes are supported | Process full `-o json` output with Python or PowerShell |
| Login has no live output | An enterprise proxy buffers streaming HTTP | See the known login limitations in the README and adjust the proxy or network |

To investigate further:

```bash
ags --version
ags status
ags doctor
ags sandbox get "<SANDBOX_ID>" -o json
```

## 10. Security and resource management

- API Keys, sandbox access tokens, and traffic tokens are credentials. Never commit them or place them in shared logs or chats.
- `ags config set api_key` stores the key in the local configuration file. Restrict file permissions on shared hosts.
- Access tokens returned by `ags sandbox create` and `ags sandbox resume` may be shown only once. Store them in a secure credential system.
- Sandbox deletion is irreversible. Deleting a template build also deletes associated sandboxes. Confirm targets with `--dry-run` or `sandbox get`.
- Set reasonable timeouts and `--auto-pause`, and periodically remove unused paused instances and template builds.
- In automation, use `--yes`, `--non-interactive`, `-o json`, and explicit error handling.
