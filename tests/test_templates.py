import json

import httpx
import pytest
from click.testing import CliRunner

from agentsphere_cli.api.client import AgentSphereClient
from agentsphere_cli.errors import ApiError
from agentsphere_cli.main import cli
from test_cli import _patch_transport, all_output, isolated_env


TEMPLATE = {
    "templateID": "tpl-1",
    "buildID": "build-1",
    "names": ["demo"],
    "buildStatus": "ready",
    "cpuCount": 2,
    "memoryMB": 8192,
}


def _set_env(monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")


def test_template_list_and_show(monkeypatch):
    _set_env(monkeypatch)
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path, dict(request.url.params)))
        if request.url.path == "/v2/templates":
            return httpx.Response(200, json=[TEMPLATE], headers={"x-next-token": "n-2"})
        return httpx.Response(200, json={**TEMPLATE, "description": "demo template"})

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    listed = runner.invoke(
        cli, ["template", "list", "--label", "env=dev", "-o", "json"]
    )
    assert listed.exit_code == 0, all_output(listed)
    data = json.loads(listed.output)["Data"]
    assert data["Items"][0]["templateID"] == "tpl-1"
    assert data["Pagination"]["NextToken"] == "n-2"

    shown = runner.invoke(cli, ["template", "show", "tpl-1", "-o", "json"])
    assert shown.exit_code == 0, all_output(shown)
    assert json.loads(shown.output)["Data"]["description"] == "demo template"
    assert calls == [
        ("GET", "/v2/templates", {"limit": "100", "labels": "env=dev"}),
        ("GET", "/templates/tpl-1", {}),
    ]


def test_template_create_builds_and_waits(isolated_env, monkeypatch):
    _set_env(monkeypatch)
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path, request.content))
        if request.method == "POST" and request.url.path == "/v3/templates":
            return httpx.Response(202, json={"templateID": "tpl-1", "buildID": "build-1"})
        if request.url.path == "/v2/templates/tpl-1/builds/build-1":
            return httpx.Response(202)
        return httpx.Response(
            200,
            json={"templateID": "tpl-1", "buildID": "build-1", "status": "ready"},
        )

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(
        cli,
        [
            "template",
            "create",
            "--name",
            "demo",
            "--from-image",
            "registry.example.com/demo:1",
            "--start-cmd",
            "python app.py",
            "--wait",
            "--poll-interval",
            "0.01",
            "-o",
            "json",
        ],
    )
    assert result.exit_code == 0, all_output(result)
    data = json.loads(result.output)["Data"]
    assert data["buildStatus"]["status"] == "ready"
    assert json.loads(calls[0][2]) == {"name": "demo"}
    assert json.loads(calls[1][2]) == {
        "fromImage": "registry.example.com/demo:1",
        "startCmd": "python app.py",
    }
    assert calls[2][1] == "/templates/tpl-1/builds/build-1/status"


def test_template_build_accepts_request_file(tmp_path, monkeypatch):
    _set_env(monkeypatch)
    request_file = tmp_path / "build.json"
    request_file.write_text(json.dumps({"fromImage": "image:1", "readyCmd": "true"}))
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            captured["body"] = json.loads(request.content)
            return httpx.Response(202)
        return httpx.Response(204)

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    built = runner.invoke(
        cli,
        ["template", "build", "tpl-1", "build-1", "--request", f"@{request_file}"],
    )
    assert built.exit_code == 0, all_output(built)
    assert captured["body"] == {"fromImage": "image:1", "readyCmd": "true"}

    deleted = runner.invoke(
        cli, ["--non-interactive", "template", "build-delete", "tpl-1", "build-1"]
    )
    assert deleted.exit_code == 0, all_output(deleted)


def test_template_wait_reports_build_error(monkeypatch):
    _set_env(monkeypatch)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/status"):
            return httpx.Response(
                200, json={"status": "error", "reason": {"message": "bad image"}}
            )
        return httpx.Response(202)

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(
        cli,
        [
            "template",
            "build",
            "tpl-1",
            "build-1",
            "--from-image",
            "bad",
            "--wait",
            "--poll-interval",
            "0.01",
        ],
    )
    assert result.exit_code == 1, all_output(result)
    assert "bad image" in all_output(result)


def test_template_client_errors():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"message": "template not found"})

    client = AgentSphereClient(
        "https://agentsandbox.example.com", "k", transport=httpx.MockTransport(handler)
    )
    with client:
        with pytest.raises(ApiError, match="template not found"):
            client.show_template("missing")
