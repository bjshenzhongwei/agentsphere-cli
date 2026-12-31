import json
import tomllib
from pathlib import Path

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


def test_sandbox_resume_text_output(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["url"] = str(request.url)
        captured["body"] = request.content
        return httpx.Response(201, json=CREATE_RESPONSE)

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "resume", "sbx-abc"])
    assert result.exit_code == 0, all_output(result)
    assert "sbx-abc" in result.output
    assert "沙箱恢复成功" in result.output
    assert "300 秒" in result.output
    assert captured == {
        "method": "POST",
        "url": "https://agentsandbox.example.com/v2/sandboxes/sbx-abc/connect",
        "body": b'{"timeout":300}',
    }


def test_sandbox_resume_custom_timeout(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = request.content
        return httpx.Response(200, json=CREATE_RESPONSE)

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(
        cli, ["sandbox", "resume", "sbx-abc", "--timeout", "900"]
    )
    assert result.exit_code == 0, all_output(result)
    assert "900 秒" in result.output
    assert captured["body"] == b'{"timeout":900}'


def test_sandbox_resume_json_output_with_jq(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(201, json=CREATE_RESPONSE)

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(
        cli,
        [
            "sandbox",
            "resume",
            "sbx-abc",
            "-o",
            "json",
            "--jq",
            ".Data.state",
        ],
    )
    assert result.exit_code == 0, all_output(result)
    assert result.output.strip() == "running"


def test_sandbox_resume_json_envelope(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(201, json=CREATE_RESPONSE)

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "resume", "sbx-abc", "-o", "json"])
    assert result.exit_code == 0, all_output(result)
    envelope = json.loads(result.output)
    assert envelope["Meta"]["Command"] == "ags sandbox resume"
    assert envelope["Data"]["sandboxID"] == "sbx-abc"
    assert envelope["Data"]["state"] == "running"
    assert envelope["Data"]["timeout"] == 300


def test_sandbox_resume_requires_credentials(isolated_env):
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "resume", "sbx-abc"])
    assert result.exit_code == 2, all_output(result)
    assert "API Key" in all_output(result)


def test_sandbox_resume_error(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"code": 404, "message": "sandbox not found"})

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "resume", "missing"])
    assert result.exit_code == 1, all_output(result)
    assert "sandbox not found" in all_output(result)


def test_sandbox_get_json(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/sandboxes/sbx-1"
        return httpx.Response(
            200,
            json={"sandboxID": "sbx-1", "state": "running", "cpuCount": 2},
        )

    _patch_transport(monkeypatch, handler)
    result = CliRunner().invoke(cli, ["sandbox", "get", "sbx-1", "-o", "json"])
    assert result.exit_code == 0, all_output(result)
    data = json.loads(result.output)["Data"]
    assert data["sandboxID"] == "sbx-1"
    assert data["cpuCount"] == 2


def test_sandbox_timeout_and_refresh(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.url.path, json.loads(request.content)))
        return httpx.Response(204)

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    timeout_result = runner.invoke(
        cli, ["sandbox", "timeout", "set", "sbx-1", "--timeout", "600"]
    )
    assert timeout_result.exit_code == 0, all_output(timeout_result)
    refresh_result = runner.invoke(
        cli, ["sandbox", "refresh", "sbx-1", "--duration", "300"]
    )
    assert refresh_result.exit_code == 0, all_output(refresh_result)
    assert calls == [
        ("/sandboxes/sbx-1/timeout", {"timeout": 600}),
        ("/sandboxes/sbx-1/refreshes", {"duration": 300}),
    ]


def test_sandbox_list_text_output_with_filters(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")
    captured = {}
    items = [
        {
            "sandboxID": "sbx-1",
            "name": "demo-1",
            "state": "running",
            "templateID": "tpl-1",
            "startedAt": "2026-01-01T00:00:00Z",
            "endAt": "2026-01-01T01:00:00Z",
        },
        {"sandboxID": "sbx-2", "state": "paused", "templateID": "tpl-1"},
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["params"] = dict(request.url.params)
        return httpx.Response(200, json=items, headers={"x-next-token": "next-token"})

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(
        cli,
        [
            "sandbox",
            "list",
            "--state",
            "running",
            "--template",
            "tpl-1",
            "--metadata",
            "owner=me",
            "--order",
            "desc",
            "--limit",
            "2",
        ],
    )
    assert result.exit_code == 0, all_output(result)
    assert "sbx-1" in result.output
    assert "demo-1" in result.output
    assert "共 2 个沙箱实例" in result.output
    assert "--next-token next-token" in result.output
    assert captured == {
        "method": "GET",
        "path": "/v2/sandboxes",
        "params": {
            "state": "running",
            "template": "tpl-1",
            "metadata": '{"owner":"me"}',
            "order": "desc",
            "limit": "2",
        },
    }


def test_sandbox_list_json_output_with_jq(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params.get("limit") == "20"
        return httpx.Response(
            200,
            json=[{"sandboxID": "sbx-123", "state": "running"}],
        )

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(
        cli,
        ["sandbox", "list", "-o", "json", "--jq", ".Data.Items[0].sandboxID"],
    )
    assert result.exit_code == 0, all_output(result)
    assert result.output.strip() == "sbx-123"


def test_sandbox_list_sends_default_limit(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["limit"] = request.url.params.get("limit")
        return httpx.Response(200, json=[])

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "list", "-o", "json"])
    assert result.exit_code == 0, all_output(result)
    assert captured["limit"] == "20"
    assert json.loads(result.output)["Data"]["Pagination"] == {
        "Limit": 20,
        "NextToken": None,
    }


def test_sandbox_list_json_includes_pagination(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=[{"sandboxID": "sbx-123", "state": "running"}],
            headers={"x-next-token": "next-456"},
        )

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "list", "-o", "json", "--limit", "20"])
    assert result.exit_code == 0, all_output(result)
    envelope = json.loads(result.output)
    assert envelope["Meta"]["Command"] == "ags sandbox list"
    assert envelope["Data"] == {
        "Items": [{"sandboxID": "sbx-123", "state": "running"}],
        "Pagination": {"Limit": 20, "NextToken": "next-456"},
    }


def test_sandbox_list_all_pages(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")
    requested_tokens = []

    def handler(request: httpx.Request) -> httpx.Response:
        token = request.url.params.get("nextToken")
        requested_tokens.append(token)
        if token is None:
            return httpx.Response(
                200,
                json=[{"sandboxID": "sbx-1", "state": "running"}],
                headers={"x-next-token": "page-2"},
            )
        return httpx.Response(200, json=[{"sandboxID": "sbx-2", "state": "paused"}])

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "list", "--all", "--limit", "1", "-o", "json"])
    assert result.exit_code == 0, all_output(result)
    data = json.loads(result.output)["Data"]
    assert [item["sandboxID"] for item in data["Items"]] == ["sbx-1", "sbx-2"]
    assert data["Pagination"] == {"Limit": 1, "NextToken": None}
    assert requested_tokens == [None, "page-2"]


def test_sandbox_list_requires_credentials(isolated_env):
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "list"])
    assert result.exit_code == 2, all_output(result)
    assert "API Key" in all_output(result)


def test_sandbox_delete_text_output(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")
    captured = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append((request.method, request.url.path, request.content))
        return httpx.Response(204)

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "delete", "sbx-123"])
    assert result.exit_code == 0, all_output(result)
    assert "已删除 1 个沙箱" in result.output
    assert "sbx-123" in result.output
    assert captured == [("DELETE", "/sandboxes/sbx-123", b"")]


def test_sandbox_delete_ignore_not_found_json(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")
    requested_paths = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested_paths.append(request.url.path)
        if request.url.path.endswith("missing"):
            return httpx.Response(404, json={"message": "sandbox not found"})
        return httpx.Response(204)

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(
        cli,
        [
            "sandbox",
            "delete",
            "sbx-1",
            "missing",
            "sbx-1",
            "--ignore-not-found",
            "-o",
            "json",
        ],
    )
    assert result.exit_code == 0, all_output(result)
    assert json.loads(result.output)["Data"] == {
        "Deleted": 1,
        "Failed": 0,
        "DryRun": False,
        "SandboxIDs": ["sbx-1", "missing"],
        "DeletedIDs": ["sbx-1"],
        "NotFoundIDs": ["missing"],
        "FailedIDs": [],
        "Errors": [],
    }
    assert requested_paths == ["/sandboxes/sbx-1", "/sandboxes/missing"]


def test_sandbox_delete_failure_returns_error(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"message": "sandbox not found"})

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "delete", "missing", "-o", "json"])
    assert result.exit_code == 1, all_output(result)
    data = json.loads(result.stdout)["Data"]
    assert data["Deleted"] == 0
    assert data["Failed"] == 1
    assert data["FailedIDs"] == ["missing"]
    assert "sandbox not found" in data["Errors"][0]["message"]
    assert "1 个沙箱删除失败" in result.output


def test_sandbox_delete_dry_run_does_not_call_api(isolated_env, monkeypatch):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(204)

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(
        cli,
        ["sandbox", "delete", "sbx-1", "sbx-2", "--dry-run", "-o", "json"],
    )
    assert result.exit_code == 0, all_output(result)
    assert calls == []
    data = json.loads(result.output)["Data"]
    assert data["DryRun"] is True
    assert data["SandboxIDs"] == ["sbx-1", "sbx-2"]


def test_sandbox_delete_tty_confirmation_can_cancel(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")
    monkeypatch.setattr("agentsphere_cli.commands.sandbox_cmd._stdin_is_tty", lambda: True)
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(204)

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "delete", "sbx-1"], input="n\n")
    assert result.exit_code == 1, all_output(result)
    assert calls == []
    assert "永久删除" in result.output
    assert "确认删除" in result.output


def test_sandbox_delete_yes_skips_tty_confirmation(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")
    monkeypatch.setattr("agentsphere_cli.commands.sandbox_cmd._stdin_is_tty", lambda: True)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(204)

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "delete", "sbx-1", "--yes"])
    assert result.exit_code == 0, all_output(result)
    assert "已删除 1 个沙箱" in result.output
    assert "确认删除" not in result.output


def test_sandbox_delete_requires_credentials(isolated_env):
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "delete", "sbx-1"])
    assert result.exit_code == 2, all_output(result)
    assert "API Key" in all_output(result)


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
    assert envelope["Meta"]["Command"] == "ags sandbox create"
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
    assert result.output.startswith("ags, version ")


def test_console_scripts_expose_ags_and_legacy_alias():
    pyproject = Path(__file__).parents[1] / "pyproject.toml"
    scripts = tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]["scripts"]
    assert scripts["ags"] == "agentsphere_cli.main:main"
    assert scripts["agentsphere"] == "agentsphere_cli.main:main"
