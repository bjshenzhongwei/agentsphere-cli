import os
import sys

import click

from . import __version__
from .commands import config, doctor, init, region, sandbox, schema, status, template
from .config import config_path, load_config


@click.group()
@click.version_option(__version__, prog_name="ags")
@click.option("--non-interactive", is_flag=True, help="关闭交互式确认")
@click.pass_context
def cli(ctx, non_interactive):
    """AgentSphere CLI - 管理华为云 AgentSphere 沙箱实例。"""
    ctx.ensure_object(dict)
    path = config_path()
    ctx.obj["config_path"] = path
    ctx.obj["config"] = load_config(path)
    ctx.obj["environ"] = dict(os.environ)
    ctx.obj["non_interactive"] = non_interactive


cli.add_command(init)
cli.add_command(config)
cli.add_command(sandbox)
cli.add_command(template)
cli.add_command(region)
cli.add_command(status)
cli.add_command(doctor)
cli.add_command(schema)


def main(args=None) -> None:
    try:
        cli(args=args, standalone_mode=False)
    except click.exceptions.Abort:
        click.echo("Aborted.", err=True)
        sys.exit(130)
    except click.exceptions.ClickException as e:
        e.show()
        sys.exit(e.exit_code)
    except click.ClickException as e:
        e.show()
        sys.exit(e.exit_code)
