import tomllib

import pytest

from agentsphere_cli.config import (
    load_config,
    mask_secret,
    resolve_settings,
    save_config,
)
from agentsphere_cli.errors import ConfigError
from agentsphere_cli.regions import region_api_url


def test_save_and_load_config(tmp_path):
    p = tmp_path / "config.toml"
    save_config({"api_key": "k", "region": "cn-north-4", "sandbox_url": None}, path=p)
    assert p.exists()
    with open(p, "rb") as f:
        data = tomllib.load(f)
    assert data == {"api_key": "k", "region": "cn-north-4"}
    assert load_config(p) == {"api_key": "k", "region": "cn-north-4"}


def test_load_config_missing_file(tmp_path):
    assert load_config(tmp_path / "nope.toml") == {}


def test_load_config_invalid_toml(tmp_path):
    p = tmp_path / "bad.toml"
    p.write_text("not [valid toml", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(p)


def test_resolve_settings_priority_flag_over_config_over_env():
    settings = resolve_settings(
        cli_values={"api_key": "flag-key", "region": "cn-east-3"},
        config={"api_key": "file-key", "region": "cn-south-1"},
        environ={"AGENTSPHERE_API_KEY": "env-key", "AGENTSPHERE_REGION": "cn-southwest-2"},
    )
    assert settings.api_key == "flag-key"
    assert settings.region == "cn-east-3"
    assert settings.api_url == region_api_url("cn-east-3")


def test_resolve_settings_config_overrides_env():
    settings = resolve_settings(
        config={"api_key": "file-key", "region": "cn-south-1"},
        environ={"AGENTSPHERE_API_KEY": "env-key", "AGENTSPHERE_REGION": "cn-southwest-2"},
    )
    assert settings.api_key == "file-key"
    assert settings.region == "cn-south-1"


def test_resolve_settings_env_as_fallback():
    settings = resolve_settings(
        config={"region": "cn-south-1"},
        environ={"AGENTSPHERE_API_KEY": "env-key"},
    )
    assert settings.api_key == "env-key"
    assert settings.region == "cn-south-1"


def test_resolve_settings_env_aliases():
    settings = resolve_settings(
        config={},
        environ={"E2B_API_KEY": "e2b-key", "E2B_API_URL": "https://agentsandbox.example.com"},
    )
    assert settings.api_key == "e2b-key"
    assert settings.api_url == "https://agentsandbox.example.com"


def test_resolve_settings_from_region_expands_api_url():
    settings = resolve_settings(
        config={"region": "cn-north-4"},
        environ={},
    )
    assert settings.api_url == "https://agentsandbox.cn-north-4.myhuaweicloud.com"


def test_resolve_settings_invalid_region():
    with pytest.raises(ConfigError):
        resolve_settings(cli_values={"region": "mars-1"}, config={}, environ={})


def test_mask_secret():
    assert mask_secret("abcdefghijk") == "abcdef...hijk"
    assert mask_secret("abc") == "ab***"
    assert mask_secret("") == ""
