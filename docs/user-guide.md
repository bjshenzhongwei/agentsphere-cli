# AgentSphere CLI（`ags`）用户手册

[简体中文](user-guide.md) | [English](user-guide.en.md)

本手册面向使用华为云 AgentSphere 沙箱的最终用户，覆盖当前 `ags` 的全部公开命令。读完“快速开始”即可完成一次从模板构建、创建沙箱到清理资源的完整操作；需要某个命令的具体参数时，可直接查阅“命令参考”。

## 1. 约定

- 带尖括号的名称是需要替换的占位符，例如 `<沙箱ID>`、`<模板ID>`、`<你的 API Key>`。
- 示例默认使用 Bash；PowerShell 中变量、重定向和管道写法需要按 PowerShell 语法调整。多行命令可以用 `\` 续行，也可以写成一行。
- 文本输出适合人工查看；JSON 输出适合脚本。`--jq` 是内置的简单点路径语法，并非完整的第三方 `jq` 程序。
- 删除、删除构建等操作不可恢复。脚本中建议显式使用 `-y` 或 `--non-interactive`。
- 遇到参数问题时，可在任意命令后加 `--help`，例如 `ags sandbox create --help`。

常用占位符：

| 占位符 | 含义 | 示例 |
| --- | --- | --- |
| `<你的 API Key>` | AgentSphere 控制台创建的 API Key | `ak-xxxxxxxx` |
| `<模板ID>` | 模板的唯一 ID | `tpl-123456` |
| `<构建ID>` | 一次模板构建/快照的唯一 ID | `build-123456` |
| `<沙箱ID>` | 运行或暂停中的沙箱实例 ID | `sbx-123456` |
| `<区域>` | 华为云区域 | `cn-north-4` |
| `<镜像地址>` | 可拉取的容器镜像 | `swr.cn-north-4.myhuaweicloud.com/team/demo:1.0` |

## 2. 安装

### 2.1 推荐安装方式

macOS 或 Linux：

```bash
curl -fsSL https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/install.sh | bash
```

Windows PowerShell：

```powershell
irm https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/install.ps1 | iex
```

安装脚本默认安装 `login`、`code` 可选依赖和华为 E2B SDK patch，安装后可直接使用模板、生命周期、Shell、文件传输、代码执行和交互式终端功能。

只安装控制面功能：

```bash
SKIP_LOGIN=1 curl -fsSL https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/install.sh | bash
```

### 2.2 使用 PyPI 安装

```bash
# 仅控制面命令
pip install agentsphere-cli

# 使用 login、exec、file 和 code 功能
pip install "agentsphere-cli[login,code]"
```

从源码开发安装：

```bash
git clone https://github.com/bjshenzhongwei/agentsphere-cli.git
cd agentsphere-cli
uv sync --extra login --extra code
```

`login`、`exec`、`file` 和 `code run` 都通过数据面访问沙箱。使用前需完成：

1. 安装 `agentsphere-e2b-patch`，安装命令见 [README 的登录说明](../README.md#登录沙箱login说明)。
2. 在 AgentSphere 控制台打开模板详情，然后进入“网络配置”查看入站网关的“公网域名”。
3. 将公网域名配置为 `sandbox_url`，例如 `https://<域名>.huaweicloud-agentnetwork.com`。
4. 运行 `ags doctor`，确认 `E2BPython`、`AgentSphereE2BPatch` 和 `SandboxGateway` 检查通过。

## 3. 快速开始

以下示例以 Bash 为例，创建名为 `demo` 的模板和沙箱。开始前请先登录 [AgentSphere 控制台](https://console.huaweicloud.com/agentsphere)，在“API Key 管理”中创建 API Key。

### 3.1 初始化并检查环境

```bash
ags init \
  --api-key "<你的 API Key>" \
  --region cn-north-4 \
  --sandbox-url "https://<网关域名>.huaweicloud-agentnetwork.com"

ags status
ags doctor
```

配置默认保存在 `~/.agentsphere/config.toml`。`ags doctor` 会检查本地配置、数据面依赖和云端 API 连通性。

### 3.2 创建并构建模板

```bash
ags template create \
  --name demo \
  --from-image "<镜像地址>" \
  --start-cmd "python3 -m http.server 8080" \
  --ready-cmd "python3 -c \"import socket; socket.create_connection(('127.0.0.1', 8080)).close()\"" \
  --wait
```

命令会完成“创建模板 → 启动默认构建 → 等待构建就绪”。成功结果包含 `templateID` 和 `buildID`。

需要保存 ID 时：

```bash
TEMPLATE_ID=$(ags template create \
  --name demo \
  --from-image "<镜像地址>" \
  --wait \
  -o json \
  --jq '.Data.templateID')
```

### 3.3 创建沙箱

```bash
SANDBOX_ID=$(ags sandbox create \
  --template "$TEMPLATE_ID" \
  --name demo-sandbox \
  --timeout 1800 \
  --auto-pause \
  -o json \
  --jq '.Data.sandboxID')
```

命令成功后，终端只打印 `<沙箱ID>`。如需查看完整返回的访问令牌和网关信息，请去掉 `--jq`：

```bash
ags sandbox create --template "$TEMPLATE_ID" -o json
```

### 3.4 使用沙箱

```bash
# 查看详情
ags sandbox get "$SANDBOX_ID"

# 执行命令
ags sandbox exec "$SANDBOX_ID" --cwd /workspace -- python app.py

# 上传并下载文件
ags sandbox file upload "$SANDBOX_ID" ./app.py /workspace/app.py
ags sandbox file download "$SANDBOX_ID" /workspace/result.json ./result.json

# 进入交互式终端；输入 exit 或按 Ctrl+D 退出
ags sandbox login "$SANDBOX_ID"
```

### 3.5 暂停、恢复和清理

```bash
ags sandbox pause "$SANDBOX_ID"
ags sandbox resume "$SANDBOX_ID" --timeout 600

ags sandbox delete "$SANDBOX_ID" --yes
ags template delete "$TEMPLATE_ID" --yes
```

删除模板构建还会级联删除使用该构建创建的沙箱。清理前请确认不再需要相关资源。

## 4. 通用规则

### 4.1 配置优先级

同一项配置的优先级为：命令参数 > 配置文件 > 环境变量。

| 配置项 | 环境变量 | 用途 |
| --- | --- | --- |
| `api_key` | `AGENTSPHERE_API_KEY`、`E2B_API_KEY` | 控制面和 E2B SDK 鉴权 |
| `region` | `AGENTSPHERE_REGION` | 推导当前区域的 API 地址 |
| `api_url` | `AGENTSPHERE_API_URL`、`E2B_API_URL` | 指定 AgentSphere API 地址 |
| `sandbox_url` | `AGENTSPHERE_SANDBOX_URL`、`E2B_SANDBOX_URL` | 数据面入站网关地址 |

很多沙箱和模板命令也支持一次性的 `--api-key`、`--api-url`、`--region`；数据面命令还支持 `--sandbox-url`。

### 4.2 输出格式

文本输出：

```bash
ags sandbox list
```

支持输出选项的命令通常使用 `-o` / `--output` 指定 `text` 或 `json`；`sandbox exec` 和 `sandbox code run` 还支持 `ndjson`。JSON 输出使用统一信封：

```bash
ags sandbox list -o json
```

结构如下：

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

提取字段：

```bash
ags sandbox list -o json --jq '.Data.Items[0].sandboxID'
```

`--jq` 支持 `Data.Items[0].sandboxID` 这类点路径和数组下标；复杂筛选请用 Python、PowerShell 或其他 JSON 工具处理完整 JSON。

`sandbox exec` 和 `sandbox code run` 支持 NDJSON。每一行都是独立 JSON 对象，适合流式处理：

```bash
ags sandbox exec "$SANDBOX_ID" --stream -o ndjson -- tail -f /var/log/app.log
```

### 4.3 退出码

| 退出码 | 含义 |
| --- | --- |
| `0` | 成功 |
| `1` | 云端调用、网络、远端命令或诊断失败 |
| `2` | 参数、配置或缺少依赖错误 |

## 5. 命令参考

### 5.1 全局帮助和版本

查看总帮助：

```bash
ags --help
```

查看各命令组帮助：

```bash
ags config --help
ags region --help
ags sandbox --help
ags template --help
```

查看沙箱命令组下的子命令：

```bash
ags sandbox code --help
ags sandbox file --help
ags sandbox timeout --help
```

查看版本：

```bash
ags --version
```

关闭交互式确认：

```bash
ags --non-interactive sandbox delete "$SANDBOX_ID"
```

### 5.2 初始化：`ags init`

使用区域配置初始化：

```bash
ags init --api-key "<你的 API Key>" --region cn-north-4
```

同时配置数据面网关：

```bash
ags init \
  --api-key "<你的 API Key>" \
  --region cn-north-4 \
  --sandbox-url "https://<网关域名>.huaweicloud-agentnetwork.com"
```

使用自定义 API 地址：

```bash
ags init \
  --api-key "<你的 API Key>" \
  --api-url https://agentsandbox.example.com
```

覆盖已有配置并以 JSON 显示结果：

```bash
ags init --api-key "<你的 API Key>" --region cn-north-4 --force -o json
```

### 5.3 本地配置

#### `ags config show`

查看当前生效配置：

```bash
ags config show
```

以 JSON 查看，API Key 仍会脱敏：

```bash
ags config show -o json
```

#### `ags config set`

设置区域：

```bash
ags config set region cn-north-4
```

设置数据面网关：

```bash
ags config set sandbox_url "https://<网关域名>.huaweicloud-agentnetwork.com"
```

更换 API Key：

```bash
ags config set api_key "<新 API Key>"
```

设置自定义 API 地址：

```bash
ags config set api_url https://agentsandbox.example.com
```

#### `ags config unset`

删除自定义 API 地址：

```bash
ags config unset api_url
```

删除数据面网关：

```bash
ags config unset sandbox_url
```

### 5.4 区域查询：`ags region list`

以文本列出区域：

```bash
ags region list
```

以 JSON 查询区域：

```bash
ags region list -o json
```

提取列表中第二个区域（当前为华北-北京四）的 API 地址：

```bash
ags region list -o json --jq '.Data[1].api_url'
```

需要按区域 ID 筛选时，请保存 `-o json` 的完整结果后交给脚本处理。

### 5.5 配置状态：`ags status`

查看当前生效状态，不访问云端：

```bash
ags status
```

以 JSON 输出：

```bash
ags status -o json
```

检查 API Key 是否已配置：

```bash
ags status -o json --jq '.Data.apiKey.present'
```

### 5.6 环境诊断：`ags doctor`

检查配置、依赖和云端 API 连通性：

```bash
ags doctor
```

只做本地检查，不访问云端：

```bash
ags doctor --offline
```

输出 JSON 供 CI 检查：

```bash
ags doctor -o json
```

### 5.7 命令结构：`ags schema`

输出全部命令、参数、必填项和帮助文本：

```bash
ags schema
```

保存为文件：

```bash
ags schema > ags-schema.json
```

## 6. 模板命令：`ags template`

模板定义镜像、资源规格、网络、存储和启动方式。模板构建完成后生成构建 ID；创建沙箱时可以使用模板 ID，也可以使用 `模板ID:构建ID` 指定快照。

### 6.1 列出模板：`ags template list`

列出模板：

```bash
ags template list
```

按标签过滤：

```bash
ags template list --label env=dev --label owner=team-a
```

自动获取全部分页：

```bash
ags template list --all -o json
```

限制每页数量并继续下一页：

```bash
ags template list --limit 20
ags template list --limit 20 --next-token "<下一页 token>"
```

提取第一个模板 ID：

```bash
ags template list -o json --jq '.Data.Items[0].templateID'
```

### 6.2 查看模板：`ags template show`

查看模板详情、规格、网关和构建列表：

```bash
ags template show "<模板ID>"
```

以 JSON 查看完整详情：

```bash
ags template show "<模板ID>" -o json
```

提取模板描述：

```bash
ags template show "<模板ID>" -o json --jq '.Data.description'
```

### 6.3 创建模板：`ags template create`

只创建模板元数据，不启动构建：

```bash
ags template create \
  --name demo \
  --description "Demo template" \
  --tag smoke-test \
  --label env=dev \
  --no-build
```

指定 CPU、内存和网关：

```bash
ags template create \
  --name demo \
  --cpu-count 2 \
  --memory-mb 8192 \
  --gateway-id "<网关ID>"
```

创建并立即构建，等待构建完成：

```bash
ags template create \
  --name demo \
  --from-image "<镜像地址>" \
  --start-cmd "python3 -m http.server 8080" \
  --ready-cmd "python3 -c \"import socket; socket.create_connection(('127.0.0.1', 8080)).close()\"" \
  --wait
```

使用完整构建请求文件，适合网络、存储、探针等高级配置：

```bash
ags template create \
  --name demo \
  --request @build-request.json \
  --wait
```

从标准输入读取构建请求：

```bash
cat build-request.json | ags template create --name demo --request -
```

调整等待参数并以 JSON 返回构建结果：

```bash
ags template create \
  --name demo \
  --from-image "<镜像地址>" \
  --wait \
  --poll-interval 5 \
  --wait-timeout 1800 \
  -o json
```

`--request` 中的字段使用 AgentSphere StartTemplateBuild 请求格式，例如：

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

#### 模板存储挂载

`template create` 和 `template build` 都支持直接挂载 OBS、SFS Turbo 和会话存储。每种存储的字段都有独立参数，不需要把配置拼成 JSON 字符串。

只读挂载 OBS 桶：

```bash
ags template create \
  --name stored-template \
  --from-image "<镜像地址>" \
  --obs-bucket my-obs-bucket \
  --obs-bucket-path /datasets \
  --obs-mount-dir /mnt/data \
  --obs-read-only
```

OBS 参数：

| 参数 | 必填 | 说明 |
| --- | --- | --- |
| `--obs-bucket` | 是 | OBS 桶名称 |
| `--obs-bucket-path` | 否 | 桶内路径，服务端默认 `/` |
| `--obs-mount-dir` | 是 | 沙箱内挂载目录，必须是 Linux 绝对路径 |
| `--obs-read-only` | 否 | 以只读方式挂载；省略时为读写 |

挂载 SFS Turbo。SFS Turbo 必须使用私网模式，并提供目标项目、VPC 和子网：

```bash
ags template create \
  --name shared-template \
  --from-image "<镜像地址>" \
  --sfs-turbo-id "<SFS Turbo ID>" \
  --sfs-share-root /share \
  --sfs-share-path /project \
  --sfs-mount-dir /mnt/shared \
  --sfs-read-only \
  --sfs-with-session-credential \
  --network-mode private \
  --target-project-id "<项目 ID>" \
  --target-vpc-id "<VPC ID>" \
  --target-subnet-id "<子网 ID>" \
  --target-security-group-id "<安全组 ID>"
```

SFS Turbo 参数：

| 参数 | 必填 | 说明 |
| --- | --- | --- |
| `--sfs-turbo-id` | 是 | SFS Turbo 文件系统 ID |
| `--sfs-share-root` | 否 | SFS Turbo 共享根路径 |
| `--sfs-share-path` | 否 | 要访问的共享路径 |
| `--sfs-mount-dir` | 是 | 沙箱内挂载目录，必须是 Linux 绝对路径 |
| `--sfs-read-only` | 否 | 以只读方式挂载；省略时为读写 |
| `--sfs-with-session-credential` | 否 | 为挂载携带会话临时凭证 |

同时配置 OBS、SFS Turbo 和会话存储：

```bash
ags template create \
  --name all-storage-template \
  --from-image "<镜像地址>" \
  --obs-bucket my-obs-bucket \
  --obs-bucket-path /input \
  --obs-mount-dir /mnt/input \
  --obs-read-only \
  --sfs-turbo-id "<SFS Turbo ID>" \
  --sfs-share-path /project \
  --sfs-mount-dir /mnt/project \
  --session-storage-mount-dir /workspace/session \
  --network-mode private \
  --target-project-id "<项目 ID>" \
  --target-vpc-id "<VPC ID>" \
  --target-subnet-id "<子网 ID>"
```

`--session-storage-mount-dir` 设置会话级存储的挂载目录，同样必须是 Linux 绝对路径。`--network-mode public` 时不能传入目标项目、VPC、子网或安全组；`private` 时项目、VPC 和子网必填，安全组可选且 `--target-security-group-id` 可重复。

上述存储参数也可以用于 `ags template build TEMPLATE_ID BUILD_ID ...`。CLI 会在调用 API 前检查必填字段、绝对路径、挂载数量，以及 SFS Turbo 与私网配置之间的关系。

### 6.4 启动构建：`ags template build`

对已有模板和构建 ID 启动基础构建：

```bash
ags template build "<模板ID>" "<构建ID>" --from-image "<镜像地址>"
```

设置启动、就绪命令并等待：

```bash
ags template build "<模板ID>" "<构建ID>" \
  --from-image "<镜像地址>" \
  --start-cmd "python3 app.py" \
  --ready-cmd "curl -fsS http://localhost:8080/health" \
  --build-type cold-start \
  --wait
```

使用高级请求文件：

```bash
ags template build "<模板ID>" "<构建ID>" --request @build-request.json --wait
```

构建失败时，`--wait` 会显示服务端返回的失败原因。

### 6.5 查询构建状态和日志：`ags template status`

查询状态：

```bash
ags template status "<模板ID>" "<构建ID>"
```

查看完整状态、日志条目和失败原因：

```bash
ags template status "<模板ID>" "<构建ID>" -o json
```

提取状态：

```bash
ags template status "<模板ID>" "<构建ID>" -o json --jq '.Data.status'
```

### 6.6 删除模板：`ags template delete`

交互确认删除：

```bash
ags template delete "<模板ID>"
```

脚本中跳过确认：

```bash
ags template delete "<模板ID>" --yes -o json
```

### 6.7 删除构建：`ags template build-delete`

交互确认删除构建：

```bash
ags template build-delete "<模板ID>" "<构建ID>"
```

在非交互脚本中删除：

```bash
ags template build-delete "<模板ID>" "<构建ID>" --yes -o json
```

删除构建会级联删除由该构建创建的沙箱，但不会影响同一模板下其他构建创建的沙箱。

## 7. 沙箱命令：`ags sandbox`

### 7.1 创建沙箱：`ags sandbox create`

按模板创建沙箱：

```bash
ags sandbox create --template "<模板ID>"
```

指定名称、存活时间、自动暂停、环境变量和元数据：

```bash
ags sandbox create \
  --template "<模板ID>" \
  --name demo-sandbox \
  --timeout 1800 \
  --auto-pause \
  --env APP_ENV=dev \
  --env LOG_LEVEL=debug \
  --metadata owner=team-a \
  --metadata project=demo
```

使用模板快照创建：

```bash
ags sandbox create --template "<模板ID>:<构建ID>"
```

超时后终止沙箱：

```bash
ags sandbox create --template "<模板ID>" --timeout 300 --no-auto-pause
```

仅提取新沙箱 ID：

```bash
SANDBOX_ID=$(ags sandbox create --template "<模板ID>" -o json --jq '.Data.sandboxID')
```

创建成功时返回的访问令牌只展示一次，请妥善保存或直接通过 JSON 输出交给后续程序。

### 7.2 列出沙箱：`ags sandbox list`

列出沙箱：

```bash
ags sandbox list
```

只列出运行中的沙箱：

```bash
ags sandbox list --state running
```

按模板、名称和元数据过滤：

```bash
ags sandbox list \
  --template "<模板ID>" \
  --template-name demo \
  --build-id "<构建ID>" \
  --sandbox-id "<沙箱ID>" \
  --name demo-sandbox \
  --metadata owner=team-a
```

每个 `--metadata KEY=VALUE` 都会作为一个查询条件；键和值会按 URL 编码。同一个键不能重复传入。

按创建时间过滤和排序：

```bash
ags sandbox list \
  --started-after 2026-12-01T00:00:00Z \
  --order desc \
  --limit 50
```

自动获取全部分页：

```bash
ags sandbox list --all -o json
```

手动继续下一页：

```bash
ags sandbox list --limit 20 --next-token "<下一页 token>"
```

以 JSON 输出全部沙箱对象：

```bash
ags sandbox list --all -o json --jq '.Data.Items'
```

> `--jq` 只支持单个点路径，因此上面的命令输出数组本身。批量逐条处理请保存完整 JSON 后交给脚本。

### 7.3 查看沙箱详情：`ags sandbox get`

以文本查看：

```bash
ags sandbox get "<沙箱ID>"
```

以 JSON 查看资源规格、生命周期、存储和网络信息：

```bash
ags sandbox get "<沙箱ID>" -o json
```

提取状态：

```bash
ags sandbox get "<沙箱ID>" -o json --jq '.Data.state'
```

### 7.4 在沙箱内执行命令：`ags sandbox exec`

执行普通命令：

```bash
ags sandbox exec "<沙箱ID>" -- ls -la
```

指定用户、工作目录、环境变量和超时：

```bash
ags sandbox exec "<沙箱ID>" \
  --user root \
  --cwd /workspace \
  --env APP_ENV=dev \
  --env FEATURE_X=1 \
  --timeout 120 \
  -- python app.py
```

执行需要 Shell 语法的命令：

```bash
ags sandbox exec "<沙箱ID>" -- bash -lc 'echo "$APP_ENV"; tail -n 20 /tmp/app.log'
```

以 JSON 返回 stdout、stderr 和退出码：

```bash
ags sandbox exec "<沙箱ID>" -o json -- printenv
```

实时输出为文本：

```bash
ags sandbox exec "<沙箱ID>" --stream -- tail -f /tmp/app.log
```

实时输出 NDJSON 事件：

```bash
ags sandbox exec "<沙箱ID>" --stream -o ndjson -- bash -lc 'echo start; sleep 1; echo done'
```

远端命令必须放在 `--` 后面，这样 `--cwd`、`-c` 等参数才会传给远端命令。远端命令退出码非零时，`ags` 在输出结果后返回退出码 `1`。

### 7.5 上传文件：`ags sandbox file upload`

上传本地文件：

```bash
ags sandbox file upload "<沙箱ID>" ./app.py /workspace/app.py
```

以 JSON 返回上传路径和字节数：

```bash
ags sandbox file upload "<沙箱ID>" ./data.csv /tmp/data.csv -o json
```

指定文件系统用户：

```bash
ags sandbox file upload "<沙箱ID>" ./app.py /workspace/app.py --user root
```

从标准输入上传二进制数据：

```bash
cat archive.tar.gz | ags sandbox file upload "<沙箱ID>" - /tmp/archive.tar.gz
```

### 7.6 下载文件：`ags sandbox file download`

下载到本地文件：

```bash
ags sandbox file download "<沙箱ID>" /workspace/result.json ./result.json
```

以 JSON 返回字节数：

```bash
ags sandbox file download "<沙箱ID>" /workspace/result.json ./result.json -o json
```

下载到标准输出：

```bash
ags sandbox file download "<沙箱ID>" /tmp/report.txt - > report.txt
```

二进制下载：

```bash
ags sandbox file download "<沙箱ID>" /tmp/result.bin ./result.bin
```

下载到标准输出时不能再使用 `-o json` 或 `--jq`，否则文本会破坏二进制数据。

### 7.7 运行代码：`ags sandbox code run`

运行 Python 代码：

```bash
ags sandbox code run "<沙箱ID>" --language python --code 'print(1 + 2)'
```

从文件运行代码：

```bash
ags sandbox code run "<沙箱ID>" --language python --file ./analysis.py
```

指定语言、环境变量和超时：

```bash
ags sandbox code run "<沙箱ID>" \
  -l python \
  -f ./app.py \
  --env DATA_PATH=/mnt/data \
  --timeout 300
```

以 JSON 获取日志、结果、错误和执行次数：

```bash
ags sandbox code run "<沙箱ID>" -l python -c 'print(42)' -o json
```

实时输出 NDJSON：

```bash
ags sandbox code run "<沙箱ID>" -l python -f ./long_task.py --stream -o ndjson
```

`code run` 需要代码解释器模板以及 `code` 可选依赖。可用语言取决于模板内实际预装解释器，CLI 不会自动安装语言运行时。

### 7.8 进入交互式终端：`ags sandbox login`

以默认用户和根目录登录：

```bash
ags sandbox login "<沙箱ID>"
```

指定用户和初始目录：

```bash
ags sandbox login "<沙箱ID>" --user root --cwd /workspace
```

临时指定数据面网关：

```bash
ags sandbox login "<沙箱ID>" \
  --sandbox-url "https://<网关域名>.huaweicloud-agentnetwork.com"
```

进入终端后输入 `exit` 或按 `Ctrl+D` 退出。终端窗口尺寸变化会自动同步。

### 7.9 暂停沙箱：`ags sandbox pause`

保存文件系统和内存状态后暂停：

```bash
ags sandbox pause "<沙箱ID>"
```

只保存文件系统状态：

```bash
ags sandbox pause "<沙箱ID>" --no-memory
```

显式保存内存状态并输出 JSON：

```bash
ags sandbox pause "<沙箱ID>" --memory -o json
```

### 7.10 恢复沙箱：`ags sandbox resume`

使用默认 300 秒存活时间恢复：

```bash
ags sandbox resume "<沙箱ID>"
```

恢复后保留 1800 秒：

```bash
ags sandbox resume "<沙箱ID>" --timeout 1800
```

以 JSON 获取恢复后的访问令牌：

```bash
ags sandbox resume "<沙箱ID>" -o json
```

如果实例已经运行，调用该命令会刷新其存活时间。恢复成功后，返回令牌应妥善保存。

### 7.11 设置存活时间：`ags sandbox timeout set`

将运行中沙箱的存活时间设置为 1800 秒：

```bash
ags sandbox timeout set "<沙箱ID>" --timeout 1800
```

缩短到 600 秒：

```bash
ags sandbox timeout set "<沙箱ID>" --timeout 600
```

以 JSON 返回设置结果：

```bash
ags sandbox timeout set "<沙箱ID>" --timeout 1800 -o json
```

该命令只适用于运行中的沙箱，允许延长或缩短存活时间。

### 7.12 刷新存活时间：`ags sandbox refresh`

心跳续期 600 秒：

```bash
ags sandbox refresh "<沙箱ID>" --duration 600
```

使用服务端默认刷新时长：

```bash
ags sandbox refresh "<沙箱ID>"
```

以 JSON 输出：

```bash
ags sandbox refresh "<沙箱ID>" --duration 600 -o json
```

`refresh` 只能延长、不能缩短，`--duration` 范围为 0-3600 秒。需要缩短存活时间时使用 `sandbox timeout set`。

### 7.13 删除沙箱：`ags sandbox delete`

交互确认删除一个沙箱：

```bash
ags sandbox delete "<沙箱ID>"
```

无需确认删除一个沙箱：

```bash
ags sandbox delete "<沙箱ID>" --yes
```

批量删除并自动去重：

```bash
ags sandbox delete "<沙箱ID1>" "<沙箱ID2>" --yes
```

预览，不发送删除请求：

```bash
ags sandbox delete "<沙箱ID1>" "<沙箱ID2>" --dry-run
```

批量删除并以 JSON 汇总成功和失败项：

```bash
ags sandbox delete "<沙箱ID1>" "<沙箱ID2>" --yes -o json
```

脚本中把 404 视为成功，便于重复清理：

```bash
ags sandbox delete "<沙箱ID>" --yes --ignore-not-found
```

标准输入不是终端时不会要求确认；在 CI 或脚本中仍建议显式使用 `--yes`。只要存在未忽略的删除失败，命令输出结果后返回退出码 `1`。

## 8. 常见工作流

### 8.1 创建临时任务沙箱并自动清理

```bash
set -euo pipefail

SANDBOX_ID=$(ags sandbox create --template "<模板ID>" --timeout 600 -o json --jq '.Data.sandboxID')
trap 'ags sandbox delete "$SANDBOX_ID" --yes >/dev/null 2>&1 || true' EXIT

ags sandbox file upload "$SANDBOX_ID" ./job.py /workspace/job.py
ags sandbox exec "$SANDBOX_ID" --cwd /workspace -- python job.py
ags sandbox file download "$SANDBOX_ID" /workspace/result.json ./result.json
```

### 8.2 暂停后跨会话恢复

```bash
ags sandbox pause "$SANDBOX_ID" --no-memory
ags sandbox get "$SANDBOX_ID" -o json --jq '.Data.state'
ags sandbox resume "$SANDBOX_ID" --timeout 1800
ags sandbox get "$SANDBOX_ID" -o json --jq '.Data.state'
```

暂停和恢复后继续使用同一个沙箱 ID。恢复完成后状态应为 `running`。

### 8.3 批量清理非运行沙箱

先预览：

```bash
ags sandbox delete "<沙箱ID1>" "<沙箱ID2>" --dry-run
```

再执行：

```bash
ags sandbox delete "<沙箱ID1>" "<沙箱ID2>" \
  --yes \
  --ignore-not-found \
  -o json
```

### 8.4 CI 中诊断环境

```bash
ags status -o json
ags doctor -o json
ags sandbox list --limit 1 -o json
```

`doctor` 或云端检查失败时，命令以非零退出码结束，可直接用于 CI 质量门禁。

## 9. 故障排查

| 现象 | 原因 | 处理方式 |
| --- | --- | --- |
| 提示缺少 API Key | 未配置或环境变量未生效 | 运行 `ags init`，或执行 `ags config set api_key <KEY>` |
| 提示缺少 API 访问地址 | 未配置区域或 `api_url` | 设置 `region` 或 `api_url`，然后运行 `ags status` |
| `login/exec/file/code` 提示缺少数据面地址 | 未配置入站网关公网域名 | 设置 `sandbox_url`，确认与模板绑定的网关一致 |
| 数据面返回 `401 invalid traffic access token` | 未安装或未生效 `agentsphere-e2b-patch` | 按 README 安装 patch，重启当前 Python 环境，再运行 `ags doctor` |
| 提示缺少 `agentsphere-e2b-patch` | 当前安装环境未包含 patch | 安装官方 patch；控制面命令仍可不安装 patch 使用 |
| `code run` 提示缺少依赖 | 未安装 `code` extra | 运行 `uv sync --extra code`，或重新安装 `agentsphere-cli[login,code]` |
| 模板构建状态为 `error` | 镜像、命令、网络或探针配置错误 | 运行 `ags template status <模板ID> <构建ID>` 查看原因 |
| 模板构建等待超时 | 构建超过 `--wait-timeout` | 调大 `--wait-timeout`，或去掉 `--wait` 后稍后再查询 |
| `resume` 后状态仍不是运行中 | 服务端恢复失败或配额不足 | 运行 `ags sandbox get`，检查 `errorMessage`、配额和网关状态 |
| `refresh` 没有明显延长 | 续期时长不足以超过当前剩余时间 | 这是服务端正常行为；需要精确调整时使用 `sandbox timeout set` |
| 删除返回 `409` | 构建正被策略引用，或沙箱状态冲突 | 根据错误消息停止引用或稍后重试，不要循环删除 |
| `--jq` 提示不支持表达式 | 仅支持点路径和数组下标 | 使用 `-o json` 输出完整结构后交给 Python/PowerShell 处理 |
| 交互终端无实时回显 | 流式 HTTP 被企业代理缓冲 | 参阅 README 的 login 已知环境限制，调整代理或网络 |

需要进一步确认当前状态时，依次运行：

```bash
ags --version
ags status
ags doctor
ags sandbox get "<沙箱ID>" -o json
```

## 10. 安全与资源管理

- API Key、沙箱访问令牌和流量令牌均属于敏感凭证，不要提交到代码仓库、共享日志或聊天记录。
- `ags config set api_key` 会把 API Key 写入本地配置文件；在共享主机上请限制文件访问权限。
- `ags sandbox create` 和 `ags sandbox resume` 返回的访问令牌可能只展示一次，应通过安全的密钥管理系统保存。
- 删除沙箱不可恢复；删除模板构建会级联删除关联沙箱。先使用 `--dry-run` 或 `sandbox get` 确认目标。
- 为沙箱设置合理超时和 `--auto-pause`，并定期清理不再使用的暂停实例和模板构建。
- 在自动化环境中显式使用 `--yes`、`--non-interactive`、`-o json` 和错误检查，避免等待交互确认。
