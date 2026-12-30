import click

from ..config import (
    mask_secret,
    save_config,
)
from ..errors import ConfigError
from ..output import build_envelope, emit_json
from ..regions import REGIONS, is_valid_region, region_api_url


@click.command()
@click.option("--api-key", required=True, help="AgentSphere API Key（控制台“API Key管理”页面创建）")
@click.option("--region", default=None, help=f"区域，可选: {', '.join(sorted(REGIONS))}")
@click.option("--api-url", default=None, help="AgentSphere API 访问地址（与 --region 二选一）")
@click.option("--sandbox-url", default=None, help="AgentSphere 数据面访问地址（入站网关公网域名，可选）")
@click.option("--force", is_flag=True, default=False, help="覆盖已存在的配置文件")
@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text", help="输出格式")
@click.pass_context
def init(ctx, api_key, region, api_url, sandbox_url, force, output):
    """初始化 CLI 凭证，写入 ~/.agentsphere/config.toml。"""
    path = ctx.obj["config_path"]
    if not force and path.exists():
        raise ConfigError(f"配置文件已存在（{path}）：如需覆盖请加 --force")

    if region and not is_valid_region(region):
        raise ConfigError(f"无效的区域 “{region}”，可用区域: {', '.join(sorted(REGIONS))}")
    if not region and not api_url:
        raise ConfigError("请通过 --region 或 --api-url 指定 API 访问地址")

    resolved_api_url = api_url or region_api_url(region)
    values = {
        "api_key": api_key,
        "region": region,
        "api_url": resolved_api_url,
        "sandbox_url": sandbox_url,
    }
    written = save_config(values, path=path)
    data = {
        "config_path": str(written),
        "region": region,
        "api_url": resolved_api_url,
        "sandbox_url": sandbox_url,
        "api_key": mask_secret(api_key),
    }
    if output == "json":
        emit_json(build_envelope("agentsphere init", data))
    else:
        click.echo(f"配置已写入 {written}")
        click.echo(f"  区域:     {region or '-'}")
        click.echo(f"  API 地址: {resolved_api_url}")
        if sandbox_url:
            click.echo(f"  沙箱网关: {sandbox_url}")
        click.echo("提示: API Key 已保存到本地配置文件，请妥善保管。")
