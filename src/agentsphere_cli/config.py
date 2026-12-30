import os
import tomllib
import tomli_w
from dataclasses import dataclass
from pathlib import Path

from .errors import ConfigError
from .regions import is_valid_region, region_api_url

CONFIG_DIR_NAME = ".agentsphere"
CONFIG_FILE_NAME = "config.toml"

CONFIG_KEYS = ("api_key", "region", "api_url", "sandbox_url")

_ENV_KEYS = {
    "api_key": ("AGENTSPHERE_API_KEY", "E2B_API_KEY"),
    "api_url": ("AGENTSPHERE_API_URL", "E2B_API_URL"),
    "sandbox_url": ("AGENTSPHERE_SANDBOX_URL", "E2B_SANDBOX_URL"),
    "region": ("AGENTSPHERE_REGION",),
}


def config_dir() -> Path:
    return Path.home() / CONFIG_DIR_NAME


def config_path() -> Path:
    return config_dir() / CONFIG_FILE_NAME


def load_config(path: Path | None = None) -> dict:
    p = path or config_path()
    if not p.exists():
        return {}
    try:
        with open(p, "rb") as f:
            data = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"配置文件解析失败（{p}）: {e}")
    if not isinstance(data, dict):
        raise ConfigError(f"配置文件格式非法（{p}）")
    return {k: v for k, v in data.items() if k in CONFIG_KEYS}


def save_config(values: dict, path: Path | None = None) -> Path:
    p = path or config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = {k: v for k, v in values.items() if v is not None}
    with open(p, "wb") as f:
        tomli_w.dump(payload, f)
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass
    return p


def mask_secret(value: str) -> str:
    if not value:
        return value
    if len(value) <= 8:
        return value[:2] + "***"
    return f"{value[:6]}...{value[-4:]}"


@dataclass
class Settings:
    api_key: str | None
    api_url: str | None
    region: str | None
    sandbox_url: str | None


def _from_env(keys: tuple[str, ...], environ: dict) -> str | None:
    for k in keys:
        v = environ.get(k)
        if v:
            return v
    return None


def resolve_settings(
    cli_values: dict | None = None,
    config: dict | None = None,
    environ: dict | None = None,
) -> Settings:
    cli_values = cli_values or {}
    config = config or {}
    environ = environ if environ is not None else dict(os.environ)

    resolved = {}
    for key in CONFIG_KEYS:
        value = cli_values.get(key)
        if not value:
            value = config.get(key)
        if not value:
            value = _from_env(_ENV_KEYS.get(key, ()), environ)
        resolved[key] = value or None

    region = resolved.get("region")
    if region is not None and not is_valid_region(region):
        raise ConfigError(
            f"无效的区域 “{region}”，可用区域: {', '.join(sorted(_region_help()))}"
        )

    if not resolved.get("api_url") and region:
        resolved["api_url"] = region_api_url(region)

    return Settings(
        api_key=resolved["api_key"],
        api_url=resolved["api_url"],
        region=resolved["region"],
        sandbox_url=resolved["sandbox_url"],
    )


def _region_help() -> dict:
    from .regions import REGIONS

    return REGIONS


def require_credentials(settings: Settings) -> None:
    if not settings.api_key:
        raise ConfigError(
            "缺少 API Key：请通过 --api-key 参数、运行 agentsphere init 配置，"
            "或设置环境变量 AGENTSPHERE_API_KEY（配置文件优先于环境变量）"
        )
    if not settings.api_url:
        raise ConfigError(
            "缺少 API 访问地址：请通过 --api-url/--region 参数、环境变量 "
            "AGENTSPHERE_API_URL/AGENTSPHERE_REGION 或运行 agentsphere init 进行配置"
        )
