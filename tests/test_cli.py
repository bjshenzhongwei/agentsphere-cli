import json

import httpx
import pytest
from click.testing import CliRunner

from agentsphere_cli.main import cli

CREATE_RESPONSE = {
    "templateID": "tpl-123",
    "sandboxID": "sbx-abc",
    "clientID": "client-1",
    "envdVersion": "1.0.0",
    "envdAccessToken": "envd-token",
    "trafficAccessToken": "traffic-token",
    "domain": "example.com",
}


def all_output(result) -> str:
    text = result.output
    try:
        text += result.stderr or ""
    except (ValueError, AttributeError):
        pass
    if result.exception is not None and not isinstance(result.exception, SystemExit):
        text += str(result.exception)
    return text


@pytest.fixture
def isolated_env(tmp_path, monkeypatch):
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("AGENTSPHERE_API_KEY", raising=False)
    monkeypatch.delenv("AGENTSPHERE_API_URL", raising=False)
    monkeypatch.delenv("AGENTSPHERE_REGION", raising=False)
    monkeypatch.delenv("AGENTSPHERE_SANDBOX_URL", raising=False)
    monkeypatch.delenv("E2B_API_KEY", raising=False)
    monkeypatch.delenv("E2B_API_URL", raising=False)
    monkeypatch.delenv("E2B_SANDBOX_URL", raising=False)
    return tmp_path


def _patch_transport(monkeypatch, handler):
    real_client = httpx.Client

    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_client(*args, **kwargs)

    monkeypatch.setattr("agentsphere_cli.api.client.httpx.Client", factory)


def _patch_agentsphere_client(monkeypatch, captured):
    from agentsphere_cli.api.client import AgentSphereClient

    class FakeClient:
        def __init__(self, api_url, api_key, **kwargs):
            captured["api_url"] = api_url
            captured["api_key"] = api_key
            captured.update(kwargs)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            pass

        def create_sandbox(self, payload):
            captured["payload"] = payload
            return dict(CREATE_RESPONSE)

    monkeypatch.setattr("agentsphere_cli.commands.sandbox_cmd.AgentSphereClient", FakeClient)


def test_sandbox_pause_text_output(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["body"] = request.content
        return httpx.Response(204)

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "pause", "sbx-123"])
    assert result.exit_code == 0, all_output(result)
    assert "sbx-123" in result.output
    assert "暂停成功" in result.output
    assert captured["url"] == "https://agentsandbox.example.com/sandboxes/sbx-123/pause"
    assert captured["body"] == b""


def test_sandbox_pause_no_memory_sends_false(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = request.content
        return httpx.Response(204)

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "pause", "sbx-123", "--no-memory"])
    assert result.exit_code == 0, all_output(result)
    assert captured["body"] == b'{"memory":false}'


def test_sandbox_pause_json_output(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(204)

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(
        cli, ["sandbox", "pause", "sbx-123", "-o", "json", "--jq", ".Data.sandboxID"]
    )
    assert result.exit_code == 0, all_output(result)
    assert result.output.strip() == "sbx-123"


def test_sandbox_pause_requires_credentials(isolated_env):
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "pause", "sbx-123"])
    assert result.exit_code == 2, all_output(result)


def test_sandbox_pause_error(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            409,
            json={"code": 409, "message": "sandbox is not in running state"},
        )

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "pause", "sbx-123"])
    assert result.exit_code == 1, all_output(result)
    assert "sandbox is not in running state" in all_output(result)


def test_sandbox_create_requires_credentials(isolated_env):
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "create", "--template", "tpl-1"])
    assert result.exit_code == 2, all_output(result)
    assert "API Key" in all_output(result)


def test_sandbox_create_requires_api_url(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "create", "--template", "tpl-1"])
    assert result.exit_code == 2, all_output(result)
    assert "API 访问地址" in all_output(result)


def test_sandbox_create_text_output(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.cn-north-4.myhuaweicloud.com")
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=CREATE_RESPONSE)

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(
        cli,
        [
            "sandbox", "create",
            "--template", "tpl-123",
            "--timeout", "300",
            "--auto-pause",
            "--name", "my-sandbox",
            "--env", "A=1",
            "--metadata", "owner=me",
        ],
    )
    assert result.exit_code == 0, all_output(result)
    assert "sbx-abc" in all_output(result)
    assert "envd-token" in all_output(result)
    assert captured["body"] == {
        "templateID": "tpl-123",
        "timeout": 300,
        "autoPause": True,
        "name": "my-sandbox",
        "envVars": {"A": "1"},
        "metadata": {"owner": "me"},
    }


def test_sandbox_create_json_output_with_jq(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_REGION", "cn-north-4")

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://agentsandbox.cn-north-4.myhuaweicloud.com/sandboxes"
        return httpx.Response(201, json=CREATE_RESPONSE)

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(
        cli,
        [
            "sandbox", "create",
            "--template", "tpl-123",
            "-o", "json",
            "--jq", ".Data.sandboxID",
        ],
    )
    assert result.exit_code == 0, all_output(result)
    assert result.output.strip() == "sbx-abc"


def test_sandbox_create_json_envelope(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(201, json=CREATE_RESPONSE)

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "create", "--template", "tpl-123", "-o", "json"])
    assert result.exit_code == 0, all_output(result)
    envelope = json.loads(result.output)
    assert envelope["Meta"]["Command"] == "agentsphere sandbox create"
    assert envelope["Data"]["sandboxID"] == "sbx-abc"


def test_sandbox_create_api_error(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            404,
            json={"code": 404, "message": "template not found", "error_code": "AgentSphere.0203"},
        )

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "create", "--template", "missing"])
    assert result.exit_code == 1, all_output(result)
    assert "template not found" in all_output(result)


def test_init_writes_config(isolated_env):
    runner = CliRunner()
    result = runner.invoke(
        cli,
        ["init", "--api-key", "secret-key", "--region", "cn-north-4", "-o", "json"],
    )
    assert result.exit_code == 0, all_output(result)
    data = json.loads(result.output)["Data"]
    assert data["region"] == "cn-north-4"
    assert data["api_url"] == "https://agentsandbox.cn-north-4.myhuaweicloud.com"
    assert "secret-key" not in result.output

    config_file = isolated_env / ".agentsphere" / "config.toml"
    content = config_file.read_text(encoding="utf-8")
    assert 'api_key = "secret-key"' in content
    assert 'region = "cn-north-4"' in content


def test_init_requires_region_or_api_url(isolated_env):
    runner = CliRunner()
    result = runner.invoke(cli, ["init", "--api-key", "k"])
    assert result.exit_code == 2


def test_init_refuses_overwrite_without_force(isolated_env):
    runner = CliRunner()
    r1 = runner.invoke(cli, ["init", "--api-key", "k", "--region", "cn-north-4"])
    assert r1.exit_code == 0, all_output(r1)
    r2 = runner.invoke(cli, ["init", "--api-key", "k2", "--region", "cn-north-4"])
    assert r2.exit_code == 2
    r3 = runner.invoke(cli, ["init", "--api-key", "k2", "--region", "cn-north-4", "--force"])
    assert r3.exit_code == 0, all_output(r3)


def test_region_list(isolated_env):
    runner = CliRunner()
    result = runner.invoke(cli, ["region", "list", "-o", "json"])
    assert result.exit_code == 0, all_output(result)
    items = json.loads(result.output)["Data"]
    codes = {item["region"] for item in items}
    assert {"cn-east-3", "cn-north-4", "cn-south-1", "cn-southwest-2"} == codes


def test_config_show_reads_init_file(isolated_env):
    runner = CliRunner()
    runner.invoke(cli, ["init", "--api-key", "secret-key", "--region", "cn-north-4"])
    result = runner.invoke(cli, ["config", "show", "-o", "json"])
    assert result.exit_code == 0, all_output(result)
    data = json.loads(result.output)["Data"]
    assert data["api_key_configured"] is True
    assert "secret-key" not in result.output
    assert data["api_url"] == "https://agentsandbox.cn-north-4.myhuaweicloud.com"


def test_version_flag(isolated_env):
    runner = CliRunner()
    result = runner.invoke(cli, ["--version"])
    assert result.exit_code == 0
