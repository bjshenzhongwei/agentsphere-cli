import importlib.util
import json
from pathlib import Path

import click

from ..api.client import AgentSphereClient
from ..config import mask_secret, require_credentials, resolve_settings
from ..errors import ApiError, CliError, ConfigError
from ..output import build_envelope, emit_json


def _settings(ctx):
    return resolve_settings(config=ctx.obj["config"], environ=ctx.obj["environ"])


@click.command("status")
@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text")
@click.pass_context
def status(ctx, output):
    """显示当前生效的配置和凭证状态，不访问云端。"""
    settings = _settings(ctx)
    path = Path(ctx.obj["config_path"])
    data = {
        "configPath": str(path),
        "configExists": path.exists(),
        "apiKey": {
            "present": bool(settings.api_key),
            "masked": mask_secret(settings.api_key) if settings.api_key else None,
        },
        "apiUrl": settings.api_url,
        "region": settings.region,
        "sandboxUrl": settings.sandbox_url,
    }
    if output == "json":
        emit_json(build_envelope("ags status", data))
        return
    click.echo(f"配置文件:   {path} ({'存在' if path.exists() else '不存在'})")
    click.echo(f"API Key:    {data['apiKey']['masked'] or '(未配置)'}")
    click.echo(f"区域:       {settings.region or '-'}")
    click.echo(f"API 地址:   {settings.api_url or '(未配置)'}")
    click.echo(f"数据面地址: {settings.sandbox_url or '(未配置)'}")


@click.command("doctor")
@click.option("--offline", is_flag=True, help="只检查本地环境，不测试 API 连通性")
@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text")
@click.pass_context
def doctor(ctx, offline, output):
    """诊断配置、依赖和 AgentSphere API 连通性。"""
    checks = []

    def add(name, state, message):
        checks.append({"name": name, "status": state, "message": message})

    path = Path(ctx.obj["config_path"])
    add("Config", "ok", f"配置文件 {path} 已加载")
    settings = None
    try:
        settings = _settings(ctx)
        require_credentials(settings)
    except ConfigError as e:
        add("Credentials", "failed", e.message)
    else:
        add("Credentials", "ok", "API Key 和 API 地址已配置")

    if settings is not None and settings.sandbox_url:
        add("SandboxGateway", "ok", "数据面访问地址已配置")
    else:
        add(
            "SandboxGateway",
            "warning",
            "未配置数据面访问地址，login/exec/file/code 命令不可用",
        )

    e2b_available = importlib.util.find_spec("e2b") is not None
    add(
        "E2BPython",
        "ok" if e2b_available else "warning",
        "e2b 可用" if e2b_available else "未安装 e2b，login/exec/file 不可用",
    )
    patch_available = importlib.util.find_spec("agentsphere_e2b_patch") is not None
    add(
        "AgentSphereE2BPatch",
        "ok" if patch_available else "warning",
        "流量令牌 patch 可用"
        if patch_available
        else "未安装 agentsphere-e2b-patch，数据面请求可能返回 401",
    )
    code_available = importlib.util.find_spec("e2b_code_interpreter") is not None
    add(
        "CodeInterpreter",
        "ok" if code_available else "warning",
        "e2b-code-interpreter 可用"
        if code_available
        else "未安装 code 可选依赖，sandbox code run 不可用",
    )

    if offline:
        add("Connectivity", "skipped", "已通过 --offline 跳过")
    elif settings is not None and settings.api_key and settings.api_url:
        try:
            with AgentSphereClient(settings.api_url, settings.api_key) as client:
                client.list_sandboxes({"limit": 1})
        except ApiError as e:
            add("Connectivity", "failed", e.message)
        else:
            add("Connectivity", "ok", "API 可达且凭证有效")
    else:
        add("Connectivity", "skipped", "缺少凭证，无法测试连通性")

    failed = any(check["status"] == "failed" for check in checks)
    data = {"ok": not failed, "checks": checks}
    if output == "json":
        emit_json(build_envelope("ags doctor", data))
    else:
        labels = {"ok": "OK", "warning": "WARN", "failed": "FAIL", "skipped": "SKIP"}
        for check in checks:
            click.echo(f"[{labels[check['status']]:4}] {check['name']}: {check['message']}")
    if failed:
        raise CliError("环境诊断发现失败项")


def _parameter_schema(param):
    return {
        "name": param.name,
        "opts": list(param.opts),
        "secondaryOpts": list(param.secondary_opts),
        "required": bool(param.required),
        "type": param.type.name,
        "help": param.help,
    }


def _command_schema(command, path):
    result = {
        "name": " ".join(path),
        "help": command.help,
        "parameters": [_parameter_schema(param) for param in command.params],
    }
    if isinstance(command, click.Group):
        result["commands"] = [
            _command_schema(child, [*path, name])
            for name, child in sorted(command.commands.items())
        ]
    return result


@click.command("schema")
@click.pass_context
def schema(ctx):
    """输出机器可读的命令和参数结构。"""
    root = ctx.parent.command
    data = _command_schema(root, ["ags"])
    click.echo(json.dumps(build_envelope("ags schema", data), ensure_ascii=False, indent=2))
