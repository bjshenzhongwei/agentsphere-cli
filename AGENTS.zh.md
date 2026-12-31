# 仓库贡献指南

[English](AGENTS.md)

## 项目结构与模块组织

`src/agentsphere_cli/` 包含 Python 包。Click 命令位于 `commands/`，`api/` 提供 HTTP 客户端和沙箱请求辅助函数。配置、输出格式、区域元数据、错误和终端处理分别位于包根目录的独立模块。测试位于 `tests/`，每项功能对应一个 `test_<area>.py` 文件。根目录的 `install.sh`、`uninstall.sh` 及其 PowerShell 对应脚本负责安装管理。`.github/workflows/` 包含 CI 与发布自动化。

## 构建、测试和开发命令

使用 Python 3.11 或更高版本以及 `uv`：

```bash
uv sync --extra login                       # 安装开发和登录依赖
uv run pytest -q                            # 运行完整测试套件
uv run pytest tests/test_cli.py -q          # 运行单个测试模块
uv run ags --help                           # 从源码检出运行 CLI
uv build                                    # 在 dist/ 中构建 wheel 和源码分发包
```

未配置代码格式化器或 linter。保持生成文件和凭证不被提交。

## 编码风格与命名约定

遵循 PEP 8：使用四个空格缩进、对导入分组排序，并在顶层定义之间保留两个空行。模块、函数和变量使用 `snake_case`，类使用 `PascalCase`，私有辅助函数使用前导下划线。在能够阐明接口时添加类型注解。除非变更明确更新契约，否则保持现有中文用户消息和 JSON 输出结构。新依赖应加入 `pyproject.toml` 并更新 `uv.lock`。在 Bash 和 PowerShell 脚本中引用变量。

## 测试指南

测试文件命名为 `tests/test_<area>.py`，测试函数命名为 `test_<behavior>`。使用 `tmp_path`、`monkeypatch`、Click 的 `CliRunner`，以及模拟 HTTP transport 或假客户端。不得依赖真实 AgentSphere 访问或真实凭证。为缺陷修复添加回归测试，并覆盖输出、错误和边界情况。CI 在 Linux 和 Windows 的 Python 3.13 上运行，因此避免依赖特定平台的行为。没有覆盖率阈值；必需检查为 `uv sync --extra login`、`uv run pytest -q` 和 `uv build`。

## 提交与 Pull Request 指南

提交摘要使用简洁的祈使句；历史中采用 `fix: keep interactive terminal prompts visible` 这类 conventional 格式。Pull Request 应说明问题和行为变化，列出已执行的验证，并关联相关 issue。在 `README.md` 中记录公开 CLI 或安装器变化，并在有助于审查时提供变更前后输出。保持改动集中，并确认 CI 在两种操作系统上通过。发布从 `v*` tag 触发，因此未经维护者协调不得创建或移动发布 tag。
