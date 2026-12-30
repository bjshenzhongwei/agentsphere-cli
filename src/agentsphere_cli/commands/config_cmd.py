import click

from ..config import CONFIG_KEYS, mask_secret
from ..errors import ConfigError
from ..output import build_envelope, emit_json
from ..regions import is_valid_region


@click.group()
def config():
    """查看或修改 CLI 本地配置（~/.agentsphere/config.toml）。"""


@config.command("show")
@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text", help="输出格式")
@click.pass_context
def config_show(ctx, output):
    """显示当前生效的配置。"""
    cfg = ctx.obj["config"]
    env = ctx.obj["environ"]
    from ..config import resolve_settings

    settings = resolve_settings(config=cfg, environ=env)
    data = {
        "config_path": str(ctx.obj["config_path"]),
        "api_key": mask_secret(settings.api_key) if settings.api_key else None,
        "api_key_configured": bool(settings.api_key),
        "region": settings.region,
        "api_url": settings.api_url,
        "sandbox_url": settings.sandbox_url,
    }
    if output == "json":
        emit_json(build_envelope("agentsphere config show", data))
    else:
        click.echo(f"配置文件: {data['config_path']}")
        click.echo(f"  API Key:     {data['api_key'] or '(未配置)'}")
        click.echo(f"  区域:        {settings.region or '-'}")
        click.echo(f"  API 地址:    {settings.api_url or '(未配置)'}")
        click.echo(f"  沙箱网关:    {settings.sandbox_url or '-'}")


@config.command("set")
@click.argument("key", type=click.Choice(CONFIG_KEYS))
@click.argument("value")
@click.pass_context
def config_set(ctx, key, value):
    """设置配置项：KEY 为 api_key / region / api_url / sandbox_url。"""
    cfg = dict(ctx.obj["config"])
    if key == "region" and value and not is_valid_region(value):
        from ..regions import REGIONS

        raise ConfigError(f"无效的区域 “{value}”，可用区域: {', '.join(sorted(REGIONS))}")
    cfg[key] = value
    from ..config import save_config

    path = save_config(cfg, path=ctx.obj["config_path"])
    click.echo(f"已设置 {key}，配置写入 {path}")


@config.command("unset")
@click.argument("key", type=click.Choice(CONFIG_KEYS))
@click.pass_context
def config_unset(ctx, key):
    """删除配置项：KEY 为 api_key / region / api_url / sandbox_url。"""
    cfg = dict(ctx.obj["config"])
    if key not in cfg:
        raise ConfigError(f"配置项 “{key}” 未设置")
    del cfg[key]
    from ..config import save_config

    path = save_config(cfg, path=ctx.obj["config_path"])
    click.echo(f"已删除 {key}，配置写入 {path}")
