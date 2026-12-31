import shlex
import sys
import threading
from pathlib import Path

import click

from ..api.client import AgentSphereClient
from ..api.sandbox import (
    DEFAULT_LIST_LIMIT,
    DEFAULT_RESUME_TIMEOUT,
    build_create_payload,
    build_list_params,
    build_resume_payload,
    parse_key_values,
)
from ..config import require_credentials, resolve_settings
from ..errors import ApiError, CliError, ConfigError
from ..output import build_envelope, emit_json, emit_ndjson

@click.group()
def sandbox():
    """管理 AgentSphere 沙箱实例。"""


def _build_client(ctx, api_key, api_url, region) -> AgentSphereClient:
    settings = resolve_settings(
        cli_values={"api_key": api_key, "api_url": api_url, "region": region},
        config=ctx.obj["config"],
        environ=ctx.obj["environ"],
    )
    require_credentials(settings)
    return AgentSphereClient(settings.api_url, settings.api_key)


def _remote_settings(ctx, api_key, api_url, region, sandbox_url=None):
    settings = resolve_settings(
        cli_values={
            "api_key": api_key,
            "api_url": api_url,
            "region": region,
            "sandbox_url": sandbox_url,
        },
        config=ctx.obj["config"],
        environ=ctx.obj["environ"],
    )
    require_credentials(settings)
    if not settings.sandbox_url:
        raise ConfigError(
            "缺少数据面访问地址（入站网关公网域名）：请在 AgentSphere 控制台的“沙箱模板”详情页"
            " → 网络配置 → 入站网关“公网域名”中查看，然后通过 --sandbox-url 参数、"
            "环境变量 AGENTSPHERE_SANDBOX_URL（或 E2B_SANDBOX_URL）或 ags init --sandbox-url 配置。"
        )
    return settings


def _connect_remote_sandbox(ctx, sandbox_id, api_key, api_url, region, sandbox_url=None):
    _require_e2b_patch()
    settings = _remote_settings(ctx, api_key, api_url, region, sandbox_url)
    from e2b import Sandbox

    try:
        return Sandbox.connect(
            sandbox_id,
            api_key=settings.api_key,
            api_url=settings.api_url,
            sandbox_url=settings.sandbox_url,
        )
    except Exception as e:
        raise CliError(f"连接沙箱失败: {e}") from e


def _fetch_sandboxes(
    client: AgentSphereClient, params: dict, fetch_all: bool
) -> tuple[list[dict], str | None]:
    if not fetch_all:
        return client.list_sandboxes(params)

    items = []
    request_params = dict(params)
    seen_tokens = set()
    while True:
        page_items, next_token = client.list_sandboxes(request_params)
        items.extend(page_items)
        if not next_token:
            return items, None
        if next_token in seen_tokens:
            raise ApiError("分页响应返回了重复的 nextToken，已停止获取以避免死循环")
        seen_tokens.add(next_token)
        request_params["nextToken"] = next_token


def _print_sandbox_list(items: list[dict], next_token: str | None) -> None:
    if not items:
        click.echo("未找到符合条件的沙箱实例。")
    else:
        headers = ("沙箱 ID", "名称", "状态", "模板 ID", "启动时间", "过期时间")
        rows = [
            tuple(
                "-" if item.get(key) in (None, "") else str(item.get(key))
                for key in ("sandboxID", "name", "state", "templateID", "startedAt", "endAt")
            )
            for item in items
        ]
        widths = [
            max(len(headers[index]), *(len(row[index]) for row in rows)) + 2
            for index in range(len(headers))
        ]
        header_line = "".join(
            f"{header:<{widths[index]}}" for index, header in enumerate(headers)
        ).rstrip()
        click.echo(header_line)
        for row in rows:
            row_line = "".join(
                f"{value:<{widths[index]}}" for index, value in enumerate(row)
            ).rstrip()
            click.echo(row_line)
        click.echo(f"共 {len(items)} 个沙箱实例。")

    if next_token:
        click.echo(
            "提示: 还有更多结果，可在原命令后追加 "
            f"--next-token {shlex.quote(next_token)} 查看下一页。"
        )


@sandbox.command("list")
@click.option("--state", type=click.Choice(["running", "paused"]), help="按沙箱状态过滤")
@click.option("--template", "template_id", help="按模板 ID 过滤")
@click.option("--template-name", help="按模板名称过滤")
@click.option("--sandbox-id", help="按沙箱 ID 过滤")
@click.option("--name", help="按沙箱名称过滤")
@click.option("--build-id", help="按模板快照 ID 过滤")
@click.option("--metadata", "metadatas", multiple=True, help="按元数据过滤，格式 KEY=VALUE，可重复")
@click.option("--started-after", metavar="RFC3339", help="只返回指定时间之后创建的沙箱")
@click.option("--order", type=click.Choice(["asc", "desc"]), help="创建时间排序方向")
@click.option(
    "--limit",
    type=click.IntRange(1, 1000),
    default=DEFAULT_LIST_LIMIT,
    show_default=True,
    help="每页数量，取值 1-1000",
)
@click.option("--next-token", help="继续获取下一页的分页 token")
@click.option("--all", "fetch_all", is_flag=True, help="自动获取全部匹配页")
@click.option("--api-key", default=None, help="AgentSphere API Key（优先级高于环境变量和配置文件）")
@click.option("--api-url", default=None, help="AgentSphere API 访问地址（优先级高于环境变量和配置文件）")
@click.option("--region", default=None, help="区域，如 cn-north-4（用于推导 API 地址）")
@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text", help="输出格式")
@click.option("--jq", "jq_expr", default=None, help="对 JSON 输出应用点路径过滤，如 .Data.Items[0].sandboxID")
@click.pass_context
def sandbox_list(
    ctx,
    state,
    template_id,
    template_name,
    sandbox_id,
    name,
    build_id,
    metadatas,
    started_after,
    order,
    limit,
    next_token,
    fetch_all,
    api_key,
    api_url,
    region,
    output,
    jq_expr,
):
    """列出当前用户的沙箱实例（对应 AgentSphere ListSandboxes API）。"""
    metadata = parse_key_values(metadatas, "--metadata")
    params = build_list_params(
        state=state,
        template_id=template_id,
        metadata=metadata,
        started_after=started_after,
        order=order,
        limit=limit,
        next_token=next_token,
        build_id=build_id,
        sandbox_id=sandbox_id,
        name=name,
        template_name=template_name,
    )
    with _build_client(ctx, api_key, api_url, region) as client:
        items, following_token = _fetch_sandboxes(client, params, fetch_all)

    data = {
        "Items": items,
        "Pagination": {"Limit": limit, "NextToken": following_token},
    }
    envelope = build_envelope("ags sandbox list", data)
    if output == "json" or jq_expr:
        emit_json(envelope, jq_expr)
    else:
        _print_sandbox_list(items, following_token)


def _stdin_is_tty() -> bool:
    try:
        return sys.stdin.isatty()
    except (AttributeError, OSError):
        return False


@sandbox.command("delete")
@click.argument("sandbox_ids", nargs=-1, required=True)
@click.option("-y", "--yes", is_flag=True, help="跳过交互式删除确认")
@click.option("--dry-run", is_flag=True, help="只显示将删除的沙箱，不发送删除请求")
@click.option("--ignore-not-found", is_flag=True, help="将沙箱不存在或已终止视为成功")
@click.option("--api-key", default=None, help="AgentSphere API Key（优先级高于环境变量和配置文件）")
@click.option("--api-url", default=None, help="AgentSphere API 访问地址（优先级高于环境变量和配置文件）")
@click.option("--region", default=None, help="区域，如 cn-north-4（用于推导 API 地址）")
@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text", help="输出格式")
@click.option("--jq", "jq_expr", default=None, help="对 JSON 输出应用点路径过滤，如 .Data.Deleted")
@click.pass_context
def sandbox_delete(
    ctx,
    sandbox_ids,
    yes,
    dry_run,
    ignore_not_found,
    api_key,
    api_url,
    region,
    output,
    jq_expr,
):
    """删除一个或多个沙箱实例（对应 AgentSphere DeleteSandbox API）。"""
    sandbox_ids = list(dict.fromkeys(sandbox_ids))
    if dry_run:
        data = {
            "Deleted": 0,
            "Failed": 0,
            "DryRun": True,
            "SandboxIDs": sandbox_ids,
            "DeletedIDs": [],
            "NotFoundIDs": [],
            "FailedIDs": [],
            "Errors": [],
        }
        envelope = build_envelope("ags sandbox delete", data)
        if output == "json" or jq_expr:
            emit_json(envelope, jq_expr)
        else:
            click.echo(
                f"Dry run：将删除以下 {len(sandbox_ids)} 个沙箱（未发送删除请求）："
            )
            for sandbox_id in sandbox_ids:
                click.echo(f"  - {sandbox_id}")
        return

    if not yes and not ctx.obj.get("non_interactive") and _stdin_is_tty():
        click.echo("以下沙箱将被永久删除，且无法恢复：")
        for sandbox_id in sandbox_ids:
            click.echo(f"  - {sandbox_id}")
        click.confirm(f"确认删除这 {len(sandbox_ids)} 个沙箱吗?", default=False, abort=True)

    deleted_ids = []
    not_found_ids = []
    failed_ids = []
    errors = []
    with _build_client(ctx, api_key, api_url, region) as client:
        for sandbox_id in sandbox_ids:
            try:
                client.delete_sandbox(sandbox_id)
            except ApiError as e:
                if e.status_code == 404 and ignore_not_found:
                    not_found_ids.append(sandbox_id)
                else:
                    failed_ids.append(sandbox_id)
                    errors.append({"sandboxID": sandbox_id, "message": e.message})
            else:
                deleted_ids.append(sandbox_id)

    data = {
        "Deleted": len(deleted_ids),
        "Failed": len(failed_ids),
        "DryRun": False,
        "SandboxIDs": sandbox_ids,
        "DeletedIDs": deleted_ids,
        "NotFoundIDs": not_found_ids,
        "FailedIDs": failed_ids,
        "Errors": errors,
    }
    if output == "json" or jq_expr:
        emit_json(build_envelope("ags sandbox delete", data), jq_expr)
    else:
        if deleted_ids:
            click.echo(f"已删除 {len(deleted_ids)} 个沙箱：")
            for sandbox_id in deleted_ids:
                click.echo(f"  - {sandbox_id}")
        if not_found_ids:
            click.echo(f"以下 {len(not_found_ids)} 个沙箱不存在或已终止（已忽略）：")
            for sandbox_id in not_found_ids:
                click.echo(f"  - {sandbox_id}")
        if errors:
            click.echo(f"以下 {len(errors)} 个沙箱删除失败：", err=True)
            for error in errors:
                click.echo(f"  - {error['sandboxID']}: {error['message']}", err=True)

    if failed_ids:
        raise CliError(f"{len(failed_ids)} 个沙箱删除失败")


@sandbox.command("create")
@click.option("--template", "template_id", required=True, help="模板 ID，支持 “模板ID:快照ID” 格式")
@click.option("--timeout", type=int, default=None, help="沙箱初始存活时长（秒），取值 1-1296000，默认 60")
@click.option(
    "--auto-pause/--no-auto-pause",
    "auto_pause",
    default=None,
    help="超时后自动暂停沙箱（默认关闭，超时后终止沙箱）",
)
@click.option("--name", default=None, help="沙箱名称：小写字母开头，仅含小写字母、数字、连字符，最长 56 字符")
@click.option("--env", "envs", multiple=True, help="环境变量 KEY=VALUE，可重复，覆盖模板配置（最多 50 条）")
@click.option("--metadata", "metas", multiple=True, help="元数据 KEY=VALUE，可重复（最多 100 条）")
@click.option("--api-key", default=None, help="AgentSphere API Key（优先级高于环境变量和配置文件）")
@click.option("--api-url", default=None, help="AgentSphere API 访问地址（优先级高于环境变量和配置文件）")
@click.option("--region", default=None, help="区域，如 cn-north-4（用于推导 API 地址）")

@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text", help="输出格式")
@click.option("--jq", "jq_expr", default=None, help="对 JSON 输出应用点路径过滤，如 .Data.sandboxID")
@click.pass_context
def create(ctx, template_id, timeout, auto_pause, name, envs, metas, api_key, api_url, region, output, jq_expr):
    """创建沙箱实例（对应 AgentSphere CreateSandbox API）。"""
    payload = build_create_payload(
        template_id=template_id,
        timeout=timeout,
        auto_pause=auto_pause,
        name=name,
        env_vars=parse_key_values(envs, "--env", 50),
        metadata=parse_key_values(metas, "--metadata", 100),
    )

    with _build_client(ctx, api_key, api_url, region) as client:
        result = client.create_sandbox(payload)

    if output == "json":
        emit_json(build_envelope("ags sandbox create", result), jq_expr)
        return
    if jq_expr:
        from ..output import query_json

        value = query_json(build_envelope("ags sandbox create", result), jq_expr)
        click.echo(value)
        return

    if not isinstance(result, dict) or "sandboxID" not in result:
        raise CliError(f"创建沙箱成功但响应格式异常: {result!r}")

    click.echo("沙箱创建成功。")
    click.echo(f"  沙箱 ID:    {result.get('sandboxID', '-')}")
    click.echo(f"  模板 ID:    {result.get('templateID', '-')}")
    click.echo(f"  客户端 ID:  {result.get('clientID', '-')}")
    click.echo(f"  访问域名:   {result.get('domain', '-')}")
    click.echo(f"  Envd 令牌:  {result.get('envdAccessToken', '-')}")
    click.echo(f"  流量令牌:   {result.get('trafficAccessToken', '-')}")
    click.echo("提示: 令牌仅此一次展示，请妥善保存；沙箱超时后将自动终止或暂停。")


@sandbox.command("pause")
@click.argument("sandbox_id")
@click.option(
    "--memory/--no-memory",
    "memory",
    default=None,
    help="是否保存内存状态（默认保存文件系统 + 内存状态到快照）",
)
@click.option("--api-key", default=None, help="AgentSphere API Key（优先级高于环境变量和配置文件）")
@click.option("--api-url", default=None, help="AgentSphere API 访问地址（优先级高于环境变量和配置文件）")
@click.option("--region", default=None, help="区域，如 cn-north-4（用于推导 API 地址）")

@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text", help="输出格式")
@click.option("--jq", "jq_expr", default=None, help="对 JSON 输出应用点路径过滤，如 .Data.sandboxID")
@click.pass_context
def pause(ctx, sandbox_id, memory, api_key, api_url, region, output, jq_expr):
    """暂停沙箱实例（对应 AgentSphere PauseSandbox API）。"""
    with _build_client(ctx, api_key, api_url, region) as client:
        client.pause_sandbox(sandbox_id, memory=memory)

    data = {
        "sandboxID": sandbox_id,
        "paused": True,
        "memory": memory,
    }
    if output == "json":
        emit_json(build_envelope("ags sandbox pause", data), jq_expr)
        return
    if jq_expr:
        from ..output import query_json

        value = query_json(build_envelope("ags sandbox pause", data), jq_expr)
        click.echo(value)
        return
    click.echo("沙箱暂停成功。")
    click.echo(f"  沙箱 ID:  {sandbox_id}")
    if memory is not None:
        click.echo(f"  内存状态: {'保存' if memory else '不保存'}")
    click.echo("提示: 可通过 ags sandbox resume 恢复已暂停的沙箱。")


@sandbox.command("resume")
@click.argument("sandbox_id")
@click.option(
    "--timeout",
    type=int,
    default=DEFAULT_RESUME_TIMEOUT,
    show_default=True,
    help="恢复后的初始存活时长（秒），取值 1-1296000",
)
@click.option("--api-key", default=None, help="AgentSphere API Key（优先级高于环境变量和配置文件）")
@click.option("--api-url", default=None, help="AgentSphere API 访问地址（优先级高于环境变量和配置文件）")
@click.option("--region", default=None, help="区域，如 cn-north-4（用于推导 API 地址）")
@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text", help="输出格式")
@click.option("--jq", "jq_expr", default=None, help="对 JSON 输出应用点路径过滤，如 .Data.sandboxID")
@click.pass_context
def resume(ctx, sandbox_id, timeout, api_key, api_url, region, output, jq_expr):
    """恢复暂停的沙箱实例（通过 AgentSphere ConnectSandboxV2 API）。"""
    payload = build_resume_payload(timeout)
    with _build_client(ctx, api_key, api_url, region) as client:
        result = client.resume_sandbox(sandbox_id, timeout=payload.get("timeout"))

    data = dict(result)
    data["sandboxID"] = sandbox_id
    data["state"] = "running"
    data["timeout"] = timeout
    envelope = build_envelope("ags sandbox resume", data)
    if output == "json":
        emit_json(envelope, jq_expr)
        return
    if jq_expr:
        from ..output import query_json

        value = query_json(envelope, jq_expr)
        click.echo(value)
        return

    click.echo("沙箱恢复成功。")
    click.echo(f"  沙箱 ID:    {sandbox_id}")
    click.echo(f"  状态:       running")
    click.echo(f"  存活时长:   {timeout} 秒")
    if result.get("envdAccessToken"):
        click.echo(f"  Envd 令牌:  {result['envdAccessToken']}")
    if result.get("trafficAccessToken"):
        click.echo(f"  流量令牌:   {result['trafficAccessToken']}")
    click.echo("提示: 令牌可用于访问沙箱，请妥善保存。")


@sandbox.command("get")
@click.argument("sandbox_id")
@click.option("--api-key", default=None)
@click.option("--api-url", default=None)
@click.option("--region", default=None)
@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text")
@click.option("--jq", "jq_expr", default=None)
@click.pass_context
def sandbox_get(ctx, sandbox_id, api_key, api_url, region, output, jq_expr):
    """查询沙箱详情（ShowSandbox API）。"""
    with _build_client(ctx, api_key, api_url, region) as client:
        result = client.show_sandbox(sandbox_id)
    if output == "json" or jq_expr:
        emit_json(build_envelope("ags sandbox get", result), jq_expr)
        return
    click.echo(f"沙箱 ID: {result.get('sandboxID', sandbox_id)}")
    click.echo(f"  名称:       {result.get('name') or '-'}")
    click.echo(f"  状态:       {result.get('state') or '-'}")
    click.echo(f"  详细状态:   {result.get('detailedState') or '-'}")
    click.echo(f"  模板 ID:    {result.get('templateID') or '-'}")
    click.echo(f"  构建 ID:    {result.get('buildID') or '-'}")
    click.echo(f"  规格:       {result.get('cpuCount', '-')}C/{result.get('memoryMB', '-')}MB")
    click.echo(f"  启动时间:   {result.get('startedAt') or '-'}")
    click.echo(f"  过期时间:   {result.get('endAt') or '-'}")
    click.echo(f"  存活时长:   {result.get('timeout', '-')} 秒")
    if result.get("errorMessage"):
        click.echo(f"  错误信息:   {result['errorMessage']}")


@sandbox.group("timeout")
def sandbox_timeout():
    """管理运行中沙箱的存活时间。"""


@sandbox_timeout.command("set")
@click.argument("sandbox_id")
@click.option(
    "--timeout",
    type=click.IntRange(60, 1296000),
    required=True,
    help="新的存活时长（秒），范围 60-1296000",
)
@click.option("--api-key", default=None)
@click.option("--api-url", default=None)
@click.option("--region", default=None)
@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text")
@click.option("--jq", "jq_expr", default=None)
@click.pass_context
def sandbox_timeout_set(
    ctx, sandbox_id, timeout, api_key, api_url, region, output, jq_expr
):
    """设置运行中沙箱的存活时间，可延长或缩短（E2B Set Sandbox Timeout）。"""
    with _build_client(ctx, api_key, api_url, region) as client:
        client.set_sandbox_timeout(sandbox_id, timeout)
    data = {"sandboxID": sandbox_id, "timeout": timeout}
    if output == "json" or jq_expr:
        emit_json(build_envelope("ags sandbox timeout set", data), jq_expr)
    else:
        click.echo(f"沙箱 {sandbox_id} 的存活时长已设置为 {timeout} 秒。")


@sandbox.command("refresh")
@click.argument("sandbox_id")
@click.option(
    "--duration",
    type=click.IntRange(0, 3600),
    default=None,
    help="延长的存活秒数，0-3600；距离上次续期不足 15 秒时按 15 秒处理",
)
@click.option("--api-key", default=None)
@click.option("--api-url", default=None)
@click.option("--region", default=None)
@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text")
@click.option("--jq", "jq_expr", default=None)
@click.pass_context
def sandbox_refresh(ctx, sandbox_id, duration, api_key, api_url, region, output, jq_expr):
    """刷新运行中沙箱的存活时间，只能延长（RefreshSandbox API）。"""
    with _build_client(ctx, api_key, api_url, region) as client:
        client.refresh_sandbox(sandbox_id, duration)
    data = {"sandboxID": sandbox_id, "duration": duration, "refreshed": True}
    if output == "json" or jq_expr:
        emit_json(build_envelope("ags sandbox refresh", data), jq_expr)
    else:
        suffix = f" {duration} 秒" if duration is not None else "（服务端默认 15 秒）"
        click.echo(f"沙箱 {sandbox_id} 存活时间已刷新{suffix}。")


@sandbox.command("exec")
@click.argument("sandbox_id")
@click.argument("command", nargs=-1, required=True)
@click.option("--user", default="root", show_default=True, help="执行用户")
@click.option("--cwd", default=None, help="工作目录")
@click.option("--env", "envs", multiple=True, help="环境变量 KEY=VALUE，可重复")
@click.option("--timeout", type=click.IntRange(1, 1296000), default=60, show_default=True)
@click.option("--stream", is_flag=True, help="实时输出 stdout/stderr；可配合 -o ndjson")
@click.option("--sandbox-url", default=None, help="AgentSphere 数据面访问地址")
@click.option("--api-key", default=None)
@click.option("--api-url", default=None)
@click.option("--region", default=None)
@click.option(
    "-o",
    "--output",
    type=click.Choice(["text", "json", "ndjson"]),
    default="text",
)
@click.option("--jq", "jq_expr", default=None)
@click.pass_context
def sandbox_exec(
    ctx,
    sandbox_id,
    command,
    user,
    cwd,
    envs,
    timeout,
    stream,
    sandbox_url,
    api_key,
    api_url,
    region,
    output,
    jq_expr,
):
    """在沙箱内执行非交互式 Shell 命令（E2B Commands API）。"""
    if output == "json" and stream:
        raise ConfigError("--stream 不能与 -o json 同时使用；实时流请使用 -o ndjson")
    if output == "ndjson" and jq_expr:
        raise ConfigError("--jq 不能与 -o ndjson 同时使用")
    if output != "json" and jq_expr:
        raise ConfigError("--jq 需要同时指定 -o json")
    env_vars = parse_key_values(envs, "--env", 50)
    rendered_command = shlex.join(command)
    callbacks = {}
    if stream:
        if output == "ndjson":
            callbacks = {
                "on_stdout": lambda data: emit_ndjson({"event": "stdout", "data": str(data)}),
                "on_stderr": lambda data: emit_ndjson({"event": "stderr", "data": str(data)}),
            }
        else:
            callbacks = {
                "on_stdout": lambda data: click.echo(str(data), nl=False),
                "on_stderr": lambda data: click.echo(str(data), nl=False, err=True),
            }

    sandbox = _connect_remote_sandbox(
        ctx, sandbox_id, api_key, api_url, region, sandbox_url
    )
    try:
        result = sandbox.commands.run(
            rendered_command,
            envs=env_vars or None,
            user=user,
            cwd=cwd,
            timeout=timeout,
            **callbacks,
        )
    except Exception as e:
        raise CliError(f"执行沙箱命令失败: {e}") from e

    data = {
        "sandboxID": sandbox_id,
        "command": rendered_command,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "exitCode": result.exit_code,
    }
    if output == "json":
        emit_json(build_envelope("ags sandbox exec", data), jq_expr)
    elif output == "ndjson":
        if stream:
            emit_ndjson({"event": "exit", "exitCode": result.exit_code})
        else:
            emit_ndjson(data)
    elif not stream:
        if result.stdout:
            click.echo(result.stdout, nl=False)
        if result.stderr:
            click.echo(result.stderr, nl=False, err=True)

    if result.exit_code != 0:
        raise CliError(f"远端命令退出码为 {result.exit_code}")


@sandbox.group("file")
def sandbox_file():
    """在本地与沙箱之间传输文件（E2B Filesystem API）。"""


def _read_local_file(path: str) -> bytes:
    if path == "-":
        stream = getattr(sys.stdin, "buffer", None)
        return stream.read() if stream is not None else sys.stdin.read().encode()
    try:
        return Path(path).read_bytes()
    except OSError as e:
        raise ConfigError(f"无法读取本地文件 “{path}”: {e}") from e


def _write_local_file(path: str, data: bytes) -> None:
    if path == "-":
        stream = getattr(sys.stdout, "buffer", None)
        if stream is None:
            raise ConfigError("当前标准输出不支持写入二进制数据")
        stream.write(data)
        stream.flush()
        return
    try:
        Path(path).write_bytes(data)
    except OSError as e:
        raise ConfigError(f"无法写入本地文件 “{path}”: {e}") from e


@sandbox_file.command("upload")
@click.argument("sandbox_id")
@click.argument("local_path")
@click.argument("remote_path")
@click.option("--user", default=None, help="文件系统操作使用的用户")
@click.option("--sandbox-url", default=None)
@click.option("--api-key", default=None)
@click.option("--api-url", default=None)
@click.option("--region", default=None)
@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text")
@click.option("--jq", "jq_expr", default=None)
@click.pass_context
def sandbox_file_upload(
    ctx,
    sandbox_id,
    local_path,
    remote_path,
    user,
    sandbox_url,
    api_key,
    api_url,
    region,
    output,
    jq_expr,
):
    """上传文件到沙箱；本地路径使用 - 可从 stdin 读取二进制。"""
    data = _read_local_file(local_path)
    sandbox = _connect_remote_sandbox(
        ctx, sandbox_id, api_key, api_url, region, sandbox_url
    )
    try:
        written = sandbox.files.write(remote_path, data, user=user)
    except Exception as e:
        raise CliError(f"上传文件失败: {e}") from e
    result = {
        "sandboxID": sandbox_id,
        "path": getattr(written, "path", remote_path),
        "bytes": len(data),
    }
    if output == "json" or jq_expr:
        emit_json(build_envelope("ags sandbox file upload", result), jq_expr)
    else:
        click.echo(f"已上传 {len(data)} 字节到 {result['path']}。")


@sandbox_file.command("download")
@click.argument("sandbox_id")
@click.argument("remote_path")
@click.argument("local_path")
@click.option("--user", default=None, help="文件系统操作使用的用户")
@click.option("--sandbox-url", default=None)
@click.option("--api-key", default=None)
@click.option("--api-url", default=None)
@click.option("--region", default=None)
@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text")
@click.option("--jq", "jq_expr", default=None)
@click.pass_context
def sandbox_file_download(
    ctx,
    sandbox_id,
    remote_path,
    local_path,
    user,
    sandbox_url,
    api_key,
    api_url,
    region,
    output,
    jq_expr,
):
    """从沙箱下载文件；本地路径使用 - 可写入 stdout。"""
    if local_path == "-" and (output == "json" or jq_expr):
        raise ConfigError("下载到 stdout 时不能同时使用 JSON 输出")
    sandbox = _connect_remote_sandbox(
        ctx, sandbox_id, api_key, api_url, region, sandbox_url
    )
    try:
        data = sandbox.files.read(remote_path, format="bytes", user=user)
    except Exception as e:
        raise CliError(f"下载文件失败: {e}") from e
    if not isinstance(data, bytes):
        data = bytes(data)
    _write_local_file(local_path, data)
    result = {
        "sandboxID": sandbox_id,
        "path": remote_path,
        "localPath": local_path,
        "bytes": len(data),
    }
    if output == "json" or jq_expr:
        emit_json(build_envelope("ags sandbox file download", result), jq_expr)
    elif local_path != "-":
        click.echo(f"已下载 {len(data)} 字节到 {local_path}。")


def _model_data(value):
    if value is None:
        return None
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, (str, int, float, bool, list, dict)):
        return value
    return str(value)


@sandbox.group("code")
def sandbox_code():
    """在代码解释器沙箱中运行代码。"""


@sandbox_code.command("run")
@click.argument("sandbox_id")
@click.option("-l", "--language", default="python", show_default=True, help="代码语言")
@click.option("-c", "--code", default=None, help="直接传入代码字符串")
@click.option("-f", "--file", "code_file", type=click.Path(exists=True, dir_okay=False), default=None)
@click.option("--env", "envs", multiple=True, help="环境变量 KEY=VALUE，可重复")
@click.option("--timeout", type=click.IntRange(1, 1296000), default=60, show_default=True)
@click.option("--stream", is_flag=True, help="实时输出代码执行日志")
@click.option("--sandbox-url", default=None)
@click.option("--api-key", default=None)
@click.option("--api-url", default=None)
@click.option("--region", default=None)
@click.option("-o", "--output", type=click.Choice(["text", "json", "ndjson"]), default="text")
@click.option("--jq", "jq_expr", default=None)
@click.pass_context
def sandbox_code_run(
    ctx,
    sandbox_id,
    language,
    code,
    code_file,
    envs,
    timeout,
    stream,
    sandbox_url,
    api_key,
    api_url,
    region,
    output,
    jq_expr,
):
    """通过 e2b-code-interpreter 执行代码；可用语言取决于模板预装环境。"""
    if (code is None) == (code_file is None):
        raise ConfigError("必须且只能指定 --code 或 --file 之一")
    if output == "json" and stream:
        raise ConfigError("--stream 不能与 -o json 同时使用")
    if jq_expr and output != "json":
        raise ConfigError("--jq 需要同时指定 -o json")
    try:
        from e2b_code_interpreter import Sandbox as CodeSandbox
    except ImportError as e:
        raise ConfigError("缺少代码解释器依赖：请运行 uv sync --extra code") from e
    source = code if code is not None else Path(code_file).read_text(encoding="utf-8")
    env_vars = parse_key_values(envs, "--env", 50)
    callbacks = {}
    if stream:
        def output_message(kind):
            def callback(message):
                line = getattr(message, "line", str(message))
                if output == "ndjson":
                    emit_ndjson({"event": kind, "data": line})
                elif kind == "stderr":
                    click.echo(line, nl=False, err=True)
                else:
                    click.echo(line, nl=False)
            return callback

        callbacks = {
            "on_stdout": output_message("stdout"),
            "on_stderr": output_message("stderr"),
        }

    _require_e2b_patch()
    settings = _remote_settings(ctx, api_key, api_url, region, sandbox_url)
    try:
        sandbox = CodeSandbox.connect(
            sandbox_id,
            api_key=settings.api_key,
            api_url=settings.api_url,
            sandbox_url=settings.sandbox_url,
        )
        execution = sandbox.run_code(
            source,
            language=language,
            envs=env_vars or None,
            timeout=timeout,
            **callbacks,
        )
    except Exception as e:
        raise CliError(f"执行沙箱代码失败: {e}") from e

    logs = execution.logs
    results = [_model_data(item) for item in execution.results]
    error = _model_data(execution.error)
    data = {
        "sandboxID": sandbox_id,
        "language": language,
        "stdout": getattr(logs, "stdout", []),
        "stderr": getattr(logs, "stderr", []),
        "results": results,
        "error": error,
    }
    if output == "json":
        emit_json(build_envelope("ags sandbox code run", data), jq_expr)
    elif output == "ndjson":
        if stream:
            emit_ndjson({"event": "result", "results": results, "error": error})
        else:
            emit_ndjson(data)
    elif not stream:
        for line in data["stdout"]:
            click.echo(line, nl=False)
        for line in data["stderr"]:
            click.echo(line, nl=False, err=True)
        for result in results:
            if isinstance(result, dict) and result.get("text") is not None:
                click.echo(result["text"])
    if error is not None:
        raise CliError("沙箱代码执行返回错误")


def _pump_output(handle, stop) -> None:
    try:
        for stdout, stderr, pty_out in handle:
            if stop.is_set():
                break
            if pty_out:
                sys.stdout.buffer.write(pty_out)
                sys.stdout.buffer.flush()
            elif stdout:
                sys.stdout.write(stdout)
                sys.stdout.flush()
            elif stderr:
                sys.stderr.write(stderr)
                sys.stderr.flush()
    except Exception:
        pass
    finally:
        stop.set()


def _require_e2b_patch() -> None:
    try:
        import agentsphere_e2b_patch  # noqa: F401
    except ImportError:
        from ..errors import ConfigError

        raise ConfigError(
            "缺少华为 E2B SDK patch（agentsphere-e2b-patch）：连接 AgentSphere 沙箱需要该 patch "
            "注入流量访问令牌，缺失时会报 401 invalid traffic access token。安装方法：\n"
            "  curl -fLO https://cci-cn-south-4.obs.cn-south-4.myhuaweicloud.com/agentsphere-e2b-patch/agentsphere_e2b_patch-0.2.0-py3-none-any.whl\n"
            "  pip install ./agentsphere_e2b_patch-0.2.0-py3-none-any.whl\n"
            "  # 或使用 uv：uv pip install ./agentsphere_e2b_patch-0.2.0-py3-none-any.whl\n"
            "详见 https://support.huaweicloud.com/sdkreference-agentsphere/agentsphere_05_0001.html"
        )


@sandbox.command("login")
@click.argument("sandbox_id")
@click.option("--user", default="root", show_default=True, help="登录用户身份（镜像需存在该用户）")
@click.option("--cwd", default="/", show_default=True, help="初始工作目录")
@click.option("--api-key", default=None, help="AgentSphere API Key（优先级高于环境变量和配置文件）")
@click.option("--api-url", default=None, help="AgentSphere API 访问地址（优先级高于环境变量和配置文件）")
@click.option("--region", default=None, help="区域，如 cn-north-4（用于推导 API 地址）")
@click.option("--sandbox-url", default=None, help="AgentSphere 数据面访问地址（入站网关公网域名，控制台沙箱模板详情页“网络配置”中查看）")

@click.pass_context
def login(ctx, sandbox_id, user, cwd, api_key, api_url, region, sandbox_url):
    """登录沙箱实例，获得交互式终端（对应 agr instance login）。"""
    from ..terminal import RawTerminal, terminal_size

    sandbox = _connect_remote_sandbox(
        ctx, sandbox_id, api_key, api_url, region, sandbox_url
    )
    from e2b.sandbox.commands.command_handle import PtySize

    click.echo(
        f"已连接沙箱 {sandbox_id}，正在建立交互式终端（输入 exit 或按 Ctrl+D 退出）...",
        err=True,
    )
    cols, rows = terminal_size()
    try:
        handle = sandbox.pty.create(
            size=PtySize(rows=rows, cols=cols), user=user, cwd=cwd, timeout=0
        )
    except Exception as e:
        raise CliError(f"建立交互式终端失败: {e}") from e

    stop = threading.Event()
    pump = threading.Thread(target=_pump_output, args=(handle, stop), daemon=True)
    pump.start()

    try:
        with RawTerminal() as term:
            while not stop.is_set():
                data = term.read_key(timeout=0.1)
                if data:
                    sandbox.pty.send_stdin(handle.pid, data)
                new_size = terminal_size()
                if new_size != (cols, rows):
                    cols, rows = new_size
                    try:
                        sandbox.pty.resize(handle.pid, PtySize(rows=rows, cols=cols))
                    except Exception:
                        pass
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        try:
            handle.kill()
        except Exception:
            pass
        click.echo("已退出沙箱终端。", err=True)
