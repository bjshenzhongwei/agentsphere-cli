import click

from ..output import build_envelope, emit_json
from ..regions import REGIONS, region_api_url


@click.group("region")
def region():
    """查询 AgentSphere 支持的区域。"""


@region.command("list")
@click.option("-o", "--output", type=click.Choice(["text", "json"]), default="text", help="输出格式")
def region_list(output):
    """列出支持的区域及其 API 访问地址。"""
    items = [
        {"region": code, "name": name, "api_url": region_api_url(code)}
        for code, name in sorted(REGIONS.items())
    ]
    if output == "json":
        emit_json(build_envelope("agentsphere region list", items))
    else:
        click.echo(f"{'区域':<16}{'名称':<14}API 访问地址")
        for item in items:
            click.echo(f"{item['region']:<16}{item['name']:<14}{item['api_url']}")
