import json
import sys
import time
from pathlib import Path

import click

from ..api.client import AgentSphereClient
from ..api.sandbox import parse_key_values
from ..config import require_credentials, resolve_settings
from ..errors import CliError, ConfigError
from ..output import build_envelope, emit_json


@click.group()
def template():
    """管理 AgentSphere 沙箱模板和构建产物。"""


def _build_client(ctx, api_key, api_url, region) -> AgentSphereClient:
    settings = resolve_settings(
        cli_values={"api_key": api_key, "api_url": api_url, "region": region},
        config=ctx.obj["config"],
        environ=ctx.obj["environ"],
    )
    require_credentials(settings)
    return AgentSphereClient(settings.api_url, settings.api_key)


def _load_json_object(value: str, option_name: str) -> dict:
    source = value
    try:
        if value == "-":
            source = sys.stdin.read()
        elif value.startswith("@"):
            source = Path(value[1:]).read_text(encoding="utf-8")
    except OSError as e:
        raise ConfigError(f"无法读取 {option_name} 文件 “{value[1:]}”: {e}") from e
    try:
        result = json.loads(source)
    except json.JSONDecodeError as e:
        raise ConfigError(f"{option_name} 不是有效 JSON: {e}") from e
    if not isinstance(result, dict):
        raise ConfigError(f"{option_name} 必须是 JSON 对象")
    return result


def _build_payload(
    request: str | None,
    from_image: str | None,
    start_cmd: str | None,
    ready_cmd: str | None,
    build_type: str | None,
) -> dict:
    payload = _load_json_object(request, "--request") if request else {}
    values = {
        "fromImage": from_image,
        "startCmd": start_cmd,
        "readyCmd": ready_cmd,
        "buildType": build_type,
    }
    payload.update({key: value for key, value in values.items() if value is not None})
    if not payload.get("fromImage"):
        raise ConfigError("启动模板构建需要 --from-image，或在 --request 中提供 fromImage")
    return payload


def _wait_for_build(
    client: AgentSphereClient,
    template_id: str,
    build_id: str,
    poll_interval: float,
    wait_timeout: float,
) -> dict:
    if poll_interval <= 0:
        raise ConfigError("--poll-interval 必须大于 0")
    if wait_timeout <= 0:
        raise ConfigError("--wait-timeout 必须大于 0")
    deadline = time.monotonic() + wait_timeout
    while True:
        result = client.show_template_build_status(template_id, build_id)
        state = result.get("status")
        if state == "ready":
            return result
        if state == "error":
            reason = result.get("reason") or {}
            message = reason.get("message") if isinstance(reason, dict) else None
            raise CliError(f"模板构建失败: {message or '服务端未提供错误原因'}")
        if time.monotonic() >= deadline:
            raise CliError(f"等待模板构建超时，当前状态: {state or 'unknown'}")
        time.sleep(min(poll_interval, max(0.01, deadline - time.monotonic())))


def _print_template_list(items: list[dict], next_token: str | None) -> None:
    if not items:
        click.echo("未找到模板。")
    else:
        headers = ("模板 ID", "名称", "构建 ID", "构建状态", "规格")
        rows = []
        for item in items:
            cpu = item.get("cpuCount", "-")
            memory = item.get("memoryMB", "-")
            rows.append(
                (
                    str(item.get("templateID") or "-"),
                    ",".join(item.get("names") or []) or "-",
                    str(item.get("buildID") or "-"),
                    str(item.get("buildStatus") or "-"),
                    f"{cpu}C/{memory}MB",
                )
            )
        widths = [
            max(len(headers[index]), *(len(row[index]) for row in rows)) + 2
            for index in range(len(headers))
        ]
        click.echo(
            "".join(
                f"{header:<{widths[index]}}" for index, header in enumerate(headers)
            ).rstrip()
        )
        for row in rows:
            click.echo(
                "".join(
                    f"{value:<{widths[index]}}" for index, value in enumerate(row)
                ).rstrip()
            )
        click.echo(f"共 {len(items)} 个模板。")
    if next_token:
        click.echo(f"提示: 下一页可使用 --next-token {next_token}。")


@template.command("list")
@click.option("--label", "labels", multiple=True, help="按标签过滤，格式 KEY=VALUE，可重复")
@click.option("--limit", type=click.IntRange(1, 100), default=100, show_default=True)
@click.option("--next-token", help="继续获取下一页的分页 token")
@click.option("--all", "fetch_all", is_flag=True, help="自动获取全部匹配页")
@click.option("--api-key", default=None)
@click.option("--api-url", default=None)
@click.option("--region", default=None)
@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text")
@click.option("--jq", "jq_expr", default=None)
@click.pass_context
def template_list(
    ctx, labels, limit, next_token, fetch_all, api_key, api_url, region, output, jq_expr
):
    """列出模板（ListTemplates API）。"""
    label_values = parse_key_values(labels, "--label", 20)
    params = {"limit": limit}
    if next_token:
        params["nextToken"] = next_token
    if label_values:
        params["labels"] = ",".join(f"{key}={value}" for key, value in label_values.items())

    with _build_client(ctx, api_key, api_url, region) as client:
        if fetch_all:
            items = []
            request_params = dict(params)
            seen = set()
            while True:
                page, following = client.list_templates(request_params)
                items.extend(page)
                if not following:
                    next_token = None
                    break
                if following in seen:
                    raise CliError("模板分页返回了重复的 nextToken，已停止获取")
                seen.add(following)
                request_params["nextToken"] = following
        else:
            items, next_token = client.list_templates(params)

    data = {"Items": items, "Pagination": {"Limit": limit, "NextToken": next_token}}
    if output == "json" or jq_expr:
        emit_json(build_envelope("ags template list", data), jq_expr)
    else:
        _print_template_list(items, next_token)


@template.command("show")
@click.argument("template_id")
@click.option("--api-key", default=None)
@click.option("--api-url", default=None)
@click.option("--region", default=None)
@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text")
@click.option("--jq", "jq_expr", default=None)
@click.pass_context
def template_show(ctx, template_id, api_key, api_url, region, output, jq_expr):
    """查询模板详情（ShowTemplate API）。"""
    with _build_client(ctx, api_key, api_url, region) as client:
        result = client.show_template(template_id)
    if output == "json" or jq_expr:
        emit_json(build_envelope("ags template show", result), jq_expr)
    else:
        click.echo(f"模板 ID: {result.get('templateID', template_id)}")
        click.echo(f"  名称:       {','.join(result.get('names') or []) or '-'}")
        click.echo(f"  描述:       {result.get('description') or '-'}")
        click.echo(f"  规格:       {result.get('cpuCount', '-')}C/{result.get('memoryMB', '-')}MB")
        click.echo(f"  网关 ID:    {result.get('gatewayID') or '-'}")
        click.echo(f"  构建数量:   {len(result.get('builds') or [])}")


@template.command("create")
@click.option("--name", required=True, help="模板名称（DNS 标签格式，最长 63 字符）")
@click.option("--description", default=None, help="模板描述")
@click.option("--cpu-count", type=click.IntRange(1, 16), default=None, help="CPU 核数")
@click.option("--memory-mb", type=int, default=None, help="内存大小（MB）")
@click.option("--gateway-id", default=None, help="网关 ID")
@click.option("--tag", "tags", multiple=True, help="模板标签，可重复")
@click.option("--label", "labels", multiple=True, help="模板标签 KEY=VALUE，可重复")
@click.option("--build/--no-build", default=False, help="创建后立即启动默认构建")
@click.option("--from-image", help="构建源镜像地址")
@click.option("--start-cmd", help="沙箱启动命令")
@click.option("--ready-cmd", help="沙箱就绪检查命令")
@click.option("--build-type", type=click.Choice(["cold-start", "snap-start"]))
@click.option("--request", help="完整 StartTemplateBuild JSON；支持 @文件、- 或 JSON 字符串")
@click.option("--wait", is_flag=True, help="等待构建完成")
@click.option("--poll-interval", type=float, default=2.0, show_default=True)
@click.option("--wait-timeout", type=float, default=3600.0, show_default=True)
@click.option("--api-key", default=None)
@click.option("--api-url", default=None)
@click.option("--region", default=None)
@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text")
@click.option("--jq", "jq_expr", default=None)
@click.pass_context
def template_create(
    ctx,
    name,
    description,
    cpu_count,
    memory_mb,
    gateway_id,
    tags,
    labels,
    build,
    from_image,
    start_cmd,
    ready_cmd,
    build_type,
    request,
    wait,
    poll_interval,
    wait_timeout,
    api_key,
    api_url,
    region,
    output,
    jq_expr,
):
    """创建模板，并可立即启动构建（CreateTemplate + StartTemplateBuild）。"""
    create_payload = {"name": name}
    values = {
        "description": description,
        "cpuCount": cpu_count,
        "memoryMB": memory_mb,
        "gatewayID": gateway_id,
    }
    create_payload.update({key: value for key, value in values.items() if value is not None})
    if tags:
        create_payload["tags"] = list(tags)
    label_values = parse_key_values(labels, "--label", 20)
    if label_values:
        create_payload["labels"] = label_values

    should_build = build or any(
        value is not None
        for value in (from_image, start_cmd, ready_cmd, build_type, request)
    )
    build_payload = None
    if should_build:
        build_payload = _build_payload(
            request, from_image, start_cmd, ready_cmd, build_type
        )
    elif wait:
        raise ConfigError("--wait 需要与 --build 或构建参数一起使用")

    with _build_client(ctx, api_key, api_url, region) as client:
        result = client.create_template(create_payload)
        template_id = result.get("templateID")
        build_id = result.get("buildID")
        if not template_id or not build_id:
            raise CliError("模板已创建，但响应缺少 templateID 或 buildID")
        if build_payload is not None:
            client.start_template_build(template_id, build_id, build_payload)
            if wait:
                result = {
                    **result,
                    "buildStatus": _wait_for_build(
                        client,
                        template_id,
                        build_id,
                        poll_interval,
                        wait_timeout,
                    ),
                }

    if output == "json" or jq_expr:
        emit_json(build_envelope("ags template create", result), jq_expr)
    else:
        click.echo("模板创建成功。")
        click.echo(f"  模板 ID:  {template_id}")
        click.echo(f"  构建 ID:  {build_id}")
        if build_payload is not None:
            click.echo("  构建:     已提交" if not wait else "  构建:     已完成")


@template.command("build")
@click.argument("template_id")
@click.argument("build_id")
@click.option("--from-image", help="构建源镜像地址")
@click.option("--start-cmd", help="沙箱启动命令")
@click.option("--ready-cmd", help="沙箱就绪检查命令")
@click.option("--build-type", type=click.Choice(["cold-start", "snap-start"]))
@click.option("--request", help="完整 StartTemplateBuild JSON；支持 @文件、- 或 JSON 字符串")
@click.option("--wait", is_flag=True, help="等待构建完成")
@click.option("--poll-interval", type=float, default=2.0, show_default=True)
@click.option("--wait-timeout", type=float, default=3600.0, show_default=True)
@click.option("--api-key", default=None)
@click.option("--api-url", default=None)
@click.option("--region", default=None)
@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text")
@click.option("--jq", "jq_expr", default=None)
@click.pass_context
def template_build(
    ctx,
    template_id,
    build_id,
    from_image,
    start_cmd,
    ready_cmd,
    build_type,
    request,
    wait,
    poll_interval,
    wait_timeout,
    api_key,
    api_url,
    region,
    output,
    jq_expr,
):
    """启动模板构建（StartTemplateBuild API）。"""
    payload = _build_payload(request, from_image, start_cmd, ready_cmd, build_type)
    with _build_client(ctx, api_key, api_url, region) as client:
        client.start_template_build(template_id, build_id, payload)
        status = None
        if wait:
            status = _wait_for_build(
                client, template_id, build_id, poll_interval, wait_timeout
            )
    data = {"templateID": template_id, "buildID": build_id, "started": True}
    if status is not None:
        data["buildStatus"] = status
    if output == "json" or jq_expr:
        emit_json(build_envelope("ags template build", data), jq_expr)
    else:
        click.echo("模板构建已提交。")
        click.echo(f"  模板 ID:  {template_id}")
        click.echo(f"  构建 ID:  {build_id}")
        if status is not None:
            click.echo("  状态:     ready")


@template.command("status")
@click.argument("template_id")
@click.argument("build_id")
@click.option("--api-key", default=None)
@click.option("--api-url", default=None)
@click.option("--region", default=None)
@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text")
@click.option("--jq", "jq_expr", default=None)
@click.pass_context
def template_status(ctx, template_id, build_id, api_key, api_url, region, output, jq_expr):
    """查询模板构建状态和日志。"""
    with _build_client(ctx, api_key, api_url, region) as client:
        result = client.show_template_build_status(template_id, build_id)
    if output == "json" or jq_expr:
        emit_json(build_envelope("ags template status", result), jq_expr)
    else:
        click.echo(f"构建状态: {result.get('status', '-')}")
        reason = result.get("reason") or {}
        if isinstance(reason, dict) and reason.get("message"):
            click.echo(f"失败原因: {reason['message']}")
        for entry in result.get("logEntries") or []:
            if isinstance(entry, dict):
                click.echo(entry.get("message") or entry)
            else:
                click.echo(entry)


@template.command("delete")
@click.argument("template_id")
@click.option("-y", "--yes", is_flag=True, help="跳过交互式删除确认")
@click.option("--api-key", default=None)
@click.option("--api-url", default=None)
@click.option("--region", default=None)
@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text")
@click.pass_context
def template_delete(ctx, template_id, yes, api_key, api_url, region, output):
    """删除模板。"""
    if not yes and not ctx.obj.get("non_interactive") and _stdin_is_tty():
        click.confirm(f"确认删除模板 {template_id} 吗?", default=False, abort=True)
    with _build_client(ctx, api_key, api_url, region) as client:
        client.delete_template(template_id)
    data = {"templateID": template_id, "deleted": True}
    if output == "json":
        emit_json(build_envelope("ags template delete", data))
    else:
        click.echo(f"模板 {template_id} 已删除。")


@template.command("build-delete")
@click.argument("template_id")
@click.argument("build_id")
@click.option("-y", "--yes", is_flag=True, help="跳过交互式删除确认")
@click.option("--api-key", default=None)
@click.option("--api-url", default=None)
@click.option("--region", default=None)
@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text")
@click.pass_context
def template_build_delete(
    ctx, template_id, build_id, yes, api_key, api_url, region, output
):
    """删除模板构建产物（DeleteTemplateBuild API）。"""
    if not yes and not ctx.obj.get("non_interactive") and _stdin_is_tty():
        click.confirm(
            f"删除构建 {build_id} 会级联删除关联沙箱，确认继续吗?",
            default=False,
            abort=True,
        )
    with _build_client(ctx, api_key, api_url, region) as client:
        client.delete_template_build(template_id, build_id)
    data = {"templateID": template_id, "buildID": build_id, "deleted": True}
    if output == "json":
        emit_json(build_envelope("ags template build-delete", data))
    else:
        click.echo(f"模板构建 {build_id} 已删除。")


def _stdin_is_tty() -> bool:
    try:
        return sys.stdin.isatty()
    except (AttributeError, OSError):
        return False
