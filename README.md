# agentsphere-cli（`ags`）

[简体中文](README.md) | [English](README.en.md)

AgentSphere CLI - 管理华为云 AgentSphere 沙箱实例的命令行工具

面向最终用户的完整命令说明、参数解释和工作流示例见 **[用户手册](docs/user-guide.md)**。

## 推荐安装方式：GitHub 一键安装脚本

推荐使用本仓库提供的一键安装脚本，无需手动克隆仓库或安装 Python 依赖。脚本直接从 GitHub 下载并完成 CLI、依赖和交互式凭证配置。

macOS / Linux（Bash）：

```bash
curl -fsSL https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/install.sh | bash
```

Windows（PowerShell）：

```powershell
irm https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/install.ps1 | iex
```

可选环境变量：`SKIP_PATCH=1`（跳过华为 E2B SDK patch，默认安装；数据面功能需要 patch）、`SKIP_LOGIN=1`（只装控制面功能，不含 e2b、code interpreter 和 patch）、`NO_CONFIG=1`（跳过凭证配置询问）：

```bash
# 示例：只安装核心功能
SKIP_LOGIN=1 curl -fsSL https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/install.sh | bash
```

安装过程中会交互式询问 API Key、区域、数据面网关域名（均会给出默认值或获取方式提示）并自动写入配置；非交互环境下自动跳过。

## 卸载

```bash
curl -fsSL https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/uninstall.sh | bash
```

Windows（PowerShell）：

```powershell
irm https://raw.githubusercontent.com/bjshenzhongwei/agentsphere-cli/main/uninstall.ps1 | iex
```

卸载 CLI 工具；对配置目录 `~/.agentsphere`（含 API Key）会询问是否删除（`NO_CONFIRM=1` 直接删除，`KEEP_CONFIG=1` 保留）。

## 功能

- `ags init` - 初始化凭证，写入 `~/.agentsphere/config.toml`
- `ags config show|set|unset` - 管理本地配置
- `ags region list` - 查询支持的区域及 API 地址
- `ags sandbox list` - 查询和过滤沙箱实例（ListSandboxes API）
- `ags sandbox delete` - 删除一个或多个沙箱实例（DeleteSandbox API）
- `ags sandbox create` - 基于模板创建沙箱实例（CreateSandbox API）
- `ags sandbox get` - 查询沙箱详情（ShowSandbox API）
- `ags sandbox pause` - 暂停沙箱实例（PauseSandbox API）
- `ags sandbox resume` - 恢复暂停的沙箱实例（ConnectSandboxV2 API）
- `ags sandbox timeout set|refresh` - 设置或刷新运行中沙箱的存活时间
- `ags sandbox exec` - 在沙箱内执行命令并支持实时输出（E2B Commands API）
- `ags sandbox file upload|download` - 上传或下载文件（E2B Filesystem API）
- `ags sandbox code run` - 在代码解释器模板中运行代码（需安装 `code` 可选依赖）
- `ags template list|show|create|build|status|delete|build-delete` - 管理模板和构建产物，支持 OBS、SFS Turbo 和会话存储挂载
- `ags sandbox login` - 登录沙箱实例，获得交互式终端（基于 E2B SDK PTY，对应 agr instance login；需安装 login 可选依赖）
- `ags status` / `ags doctor` - 查看本地配置，或诊断依赖和云端连通性
- `ags schema` - 输出机器可读的命令与参数结构

## 安装与使用

推荐直接使用上方的 GitHub 一键安装脚本。安装完成后，可以直接运行 `ags` 命令；旧命令名 `agentsphere` 保留为兼容别名。

以下示例使用 `uv run`，适用于从源码开发和调试：

```bash
git clone https://github.com/bjshenzhongwei/agentsphere-cli.git
cd agentsphere-cli
uv sync

# 安装 E2B 数据面（login/exec/file）和代码解释器（code run）依赖
uv sync --extra login --extra code

# 连接 AgentSphere 沙箱还需安装华为官方 E2B SDK patch（见“登录沙箱说明”）

# 初始化凭证（API Key 在 AgentSphere 控制台“API Key管理”页面创建）
uv run ags init --api-key <你的API Key> --region cn-north-4

# 查看当前配置
uv run ags config show

# 列出沙箱实例（文本摘要）
uv run ags sandbox list

# 过滤并输出 JSON
uv run ags sandbox list --state running --template <模板ID> --limit 20 -o json

# 只提取沙箱 ID
uv run ags sandbox list -o json --jq '.Data.Items[0].sandboxID'

# 自动获取所有匹配的分页
uv run ags sandbox list --all -o json

# 预览将要删除的沙箱（不发送删除请求）
uv run ags sandbox delete <沙箱ID> --dry-run

# 删除沙箱；交互终端中会要求确认
uv run ags sandbox delete <沙箱ID>

# 脚本中批量幂等删除
uv run ags sandbox delete <沙箱ID1> <沙箱ID2> --yes --ignore-not-found -o json

# 创建沙箱实例
uv run ags sandbox create --template <模板ID> --timeout 300 --auto-pause

# JSON 输出 + 点路径过滤
uv run ags sandbox create --template <模板ID> -o json --jq '.Data.sandboxID'

# 暂停沙箱实例（--no-memory 只保存文件系统状态，默认保存文件系统 + 内存状态）
uv run ags sandbox pause <沙箱ID>
uv run ags sandbox pause <沙箱ID> --no-memory

# 恢复暂停的沙箱，并将存活时长设置为 600 秒
uv run ags sandbox resume <沙箱ID> --timeout 600

# 查询详情，修改或延长存活时间
uv run ags sandbox get <沙箱ID>
uv run ags sandbox timeout set <沙箱ID> --timeout 1800
uv run ags sandbox refresh <沙箱ID> --duration 600

# 执行 Shell 命令；远端命令放在 -- 后
uv run ags sandbox exec <沙箱ID> --cwd /workspace -- python app.py
uv run ags sandbox exec <沙箱ID> --stream -o ndjson -- tail -f /tmp/app.log

# 上传、下载文件；- 表示本地 stdin/stdout
uv run ags sandbox file upload <沙箱ID> ./app.py /workspace/app.py
uv run ags sandbox file download <沙箱ID> /workspace/result.json ./result.json

# 通过代码解释器模板运行代码
uv run ags sandbox code run <沙箱ID> -l python -c "print('hello')"

# 管理模板和异步构建
uv run ags template list
uv run ags template show <模板ID>
uv run ags template create --name demo --from-image <镜像地址> --wait
uv run ags template status <模板ID> <构建ID>

# 本地检查和机器可读命令结构
uv run ags status
uv run ags doctor
uv run ags schema

# 登录沙箱实例（交互式终端；需配置数据面网关域名，见下方说明）
uv run ags sandbox login <沙箱ID>
uv run ags sandbox login <沙箱ID> --user root --cwd /app
```

### 沙箱列表说明

`ags sandbox list` 对应华为云 [查询沙箱列表 - ListSandboxes](https://support.huaweicloud.com/api-agentsphere/ListSandboxes.html)，支持以下过滤与分页参数：

| 参数 | 说明 |
| --- | --- |
| `--state running\|paused` | 按状态过滤；不传时由 API 返回默认范围（排除 warm pool 中的暂停沙箱） |
| `--template` / `--template-name` | 按模板 ID / 模板名称过滤 |
| `--sandbox-id` / `--name` | 按沙箱 ID / 沙箱名称过滤 |
| `--build-id` | 按模板快照 ID 过滤 |
| `--metadata KEY=VALUE` | 按元数据过滤，可重复；键值按 URL 编码的查询参数提交 |
| `--started-after RFC3339` | 只返回指定时间之后创建的沙箱 |
| `--order asc\|desc` | 按创建时间升序或降序排列 |
| `--limit N` | 每页数量，取值 1-1000，默认 20；不会省略该参数 |
| `--next-token TOKEN` | 从指定分页 token 继续查询 |
| `--all` | 自动遍历全部分页；不改变 API 的过滤规则 |

JSON 输出沿用统一信封，`Data.Items` 为当前页的沙箱数组，`Data.Pagination.NextToken` 非空时表示还有下一页。传入 `--all` 时 `Items` 包含全部页，`NextToken` 为 `null`。

### 沙箱删除说明

`ags sandbox delete SANDBOX_ID [SANDBOX_ID...]` 对应华为云 [删除沙箱 - DeleteSandbox](https://support.huaweicloud.com/api-agentsphere/DeleteSandbox.html)。删除不可恢复，脚本中可使用 `--ignore-not-found` 将“沙箱不存在或已终止”视为成功。

- 交互终端默认显示目标列表并要求确认，`-y` / `--yes` 可跳过确认；标准输入不是终端时自动跳过确认。
- `--dry-run` 只显示目标列表，不调用 API，也不要求凭证。
- 重复的沙箱 ID 只删除一次；批量删除会继续处理其余 ID，并在 `Data` 中返回 `Deleted`、`Failed`、`DeletedIDs`、`NotFoundIDs`、`FailedIDs` 和 `Errors`。
- 只要存在未忽略的删除失败，命令在输出结果后以退出码 `1` 结束。

### 恢复沙箱说明

`ags sandbox resume SANDBOX_ID` 对应华为云 [连接沙箱（v2）- ConnectSandboxV2](https://support.huaweicloud.com/api-agentsphere/ConnectSandboxV2.html)。暂停的沙箱会恢复运行；如果沙箱已经运行，该接口会刷新存活时间。`--timeout` 指定恢复后的初始存活时长（秒），取值 1-1296000，默认 300。

成功时文本输出显示沙箱 ID、状态和存活时长；使用 `-o json` 时可从 `Data` 读取 API 返回的访问令牌，`--jq '.Data.sandboxID'` 等点路径过滤同样可用。

### 模板与沙箱高级操作说明

`ags template` 覆盖模板创建、查询、删除以及构建的启动、状态和删除。`template create --from-image ...` 会在创建模板后自动提交构建；`--wait` 会轮询到 `ready`，遇到 `error` 时输出服务端返回的原因。复杂的构建参数可通过 `--request @build.json`、内联 JSON 或 `--request -`（标准输入）传入。删除模板构建会级联删除由该构建启动的沙箱。

模板创建和构建提供独立的存储挂载参数：OBS 使用 `--obs-bucket`、`--obs-bucket-path`、`--obs-mount-dir` 和 `--obs-read-only`；SFS Turbo 使用 `--sfs-turbo-id`、`--sfs-share-root`、`--sfs-share-path`、`--sfs-mount-dir`、`--sfs-read-only` 和 `--sfs-with-session-credential`；会话存储使用 `--session-storage-mount-dir`。SFS Turbo 还需使用 `--network-mode private` 并提供项目、VPC、子网参数。完整示例见[用户手册](docs/user-guide.md#模板存储挂载)。

`sandbox timeout set` 可延长或缩短运行中沙箱的存活时间；`sandbox refresh` 只能延长，适合作为心跳续期。`sandbox get` 返回服务端的详细状态、资源规格、生命周期和存储配置。

`sandbox exec`、`sandbox file` 和 `sandbox code run` 使用 E2B 数据面协议，需要配置数据面网关地址并安装 `agentsphere-e2b-patch`。`exec --stream -o ndjson` 每行输出一个 JSON 事件，适合脚本或日志采集。`code run` 的可用语言取决于代码解释器模板实际预装的环境。

`ags --non-interactive` 可关闭删除确认；`ags status` 不访问网络，`ags doctor` 默认额外检查 API 连通性，使用 `--offline` 可只检查本地配置和依赖。

### 登录沙箱（login）说明

login 基于 E2B SDK 的 PTY 能力实现交互式终端。

**安装 E2B SDK 及华为官方 patch**（patch 会把流量访问令牌自动注入 envd 请求头，来源见[配置本地E2B SDK执行环境](https://support.huaweicloud.com/sdkreference-agentsphere/agentsphere_05_0001.html)）：

```bash
uv sync --extra login

# 下载并安装华为官方 E2B SDK patch
curl -fLO https://cci-cn-south-4.obs.cn-south-4.myhuaweicloud.com/agentsphere-e2b-patch/agentsphere_e2b_patch-0.2.0-py3-none-any.whl
uv pip install ./agentsphere_e2b_patch-0.2.0-py3-none-any.whl
```

**配置数据面访问地址**（入站网关公网域名）：

```bash
# 方式一：环境变量
export AGENTSPHERE_SANDBOX_URL=https://<网关域名>.huaweicloud-agentnetwork.com

# 方式二：写入配置
uv run ags init --api-key <KEY> --region cn-north-4 --sandbox-url https://<网关域名>.huaweicloud-agentnetwork.com

# 方式三：命令行参数
uv run ags sandbox login <沙箱ID> --sandbox-url https://<网关域名>.huaweicloud-agentnetwork.com
```

网关域名获取方式：AgentSphere 控制台 → 沙箱模板 → 模板详情 → 网络配置 → 入站网关的"公网域名"（格式 `https://<域名>.huaweicloud-agentnetwork.com`，须与模板绑定的网关一致）。详见[配置本地E2B SDK执行环境](https://support.huaweicloud.com/sdkreference-agentsphere/agentsphere_05_0001.html)。
登录后输入 `exit` 或按 Ctrl+D 退出；终端窗口尺寸变化会自动同步（resize）。

#### login 已知环境限制

- 部分企业网络安全设备可能对 `*.huaweicloud-agentnetwork.com` 弹出风险提醒（302 重定向）：在浏览器中访问一次网关域名并点击"接受风险并访问"，或申请加白名单。
- PTY 输出依赖流式 HTTP 响应：部分网络环境可能对流式响应做 buffering，导致输出无法实时返回（症状：连接成功但终端无回显）。
- 沙箱镜像需存在登录用户（默认 `root`）及其可写的工作目录（默认 `/`），否则用 `--user`/`--cwd` 指定。

## 凭证解析优先级

命令行参数 > 配置文件 `~/.agentsphere/config.toml` > 环境变量（`AGENTSPHERE_API_KEY`，兼容 `E2B_API_KEY`；
`AGENTSPHERE_API_URL`/`AGENTSPHERE_REGION`，兼容 `E2B_API_URL`；环境变量作为兜底）。

## 沙箱创建参数

| 参数 | 说明 |
| --- | --- |
| `--template` | 必填，模板 ID，支持 `模板ID:快照ID` 格式 |
| `--timeout` | 初始存活时长（秒），1-1296000，默认 60 |
| `--auto-pause/--no-auto-pause` | 超时后自动暂停沙箱（默认关闭，超时终止） |
| `--name` | 沙箱名称（DNS 标签格式，最长 56 字符） |
| `--env KEY=VALUE` | 环境变量，可重复，最多 50 条 |
| `--metadata KEY=VALUE` | 元数据，可重复，最多 100 条 |

## 退出码

- `0` 成功
- `1` 通用错误（API 调用失败、网络错误等）
- `2` 配置错误（缺少凭证、参数非法等）

## 测试

```bash
uv run pytest
```

## 其他安装方式（可选）

如果不使用 GitHub 一键安装脚本，也可以通过 PyPI 安装：

```bash
# 从 PyPI 安装（核心功能）
pip install agentsphere-cli
# 或
uv tool install agentsphere-cli

# 含 login、exec、file 和 code 功能
pip install "agentsphere-cli[login,code]"

# 不安装，直接运行
uvx --from agentsphere-cli ags region list
```

## 发布（Release）

1. 本地构建：`uv build`（生成 `dist/*.whl` 和 `dist/*.tar.gz`）
2. 推送 tag 自动触发 `.github/workflows/release.yml`（测试 → 构建 → 发布 PyPI → 创建 GitHub Release 并附产物）：
   ```bash
   git tag -a vX.Y.Z -m "Release vX.Y.Z"
   git push origin vX.Y.Z
   ```
   将 `X.Y.Z` 替换为实际发布的语义化版本号。
   PyPI 发布采用 Trusted Publishing（无需 token）。首次发布前需在 PyPI 一次性配置：
   - 登录 [pypi.org](https://pypi.org) → 账户设置 → **Publishing** → **Add a new pending publisher**
   - 填写 PyPI project name（`agentsphere-cli`）、Owner（GitHub 用户名）、Repository（`agentsphere-cli`）、Workflow name（`release.yml`）、Environment（`pypi`）
   - （可选）在 GitHub 仓库 Settings → Environments 创建名为 `pypi` 的 environment
3. 本地手动发布（备选）：
   ```bash
   uv build
   uv publish --token pypi-xxxx   # token 在 PyPI 账户 Settings → API tokens 生成
   ```

## License

[MIT](LICENSE)
