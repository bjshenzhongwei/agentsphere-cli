import json

import httpx
from click.testing import CliRunner

from agentsphere_cli.main import cli
from test_cli import _patch_transport, all_output, isolated_env


def test_status_does_not_require_credentials(isolated_env):
    result = CliRunner().invoke(cli, ["status", "-o", "json"])
    assert result.exit_code == 0, all_output(result)
    data = json.loads(result.output)["Data"]
    assert data["apiKey"]["present"] is False
    assert data["configExists"] is False


def test_doctor_offline_reports_warnings(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")
    result = CliRunner().invoke(cli, ["doctor", "--offline", "-o", "json"])
    assert result.exit_code == 0, all_output(result)
    data = json.loads(result.output)["Data"]
    checks = {item["name"]: item["status"] for item in data["checks"]}
    assert checks["Credentials"] == "ok"
    assert checks["Connectivity"] == "skipped"


def test_doctor_checks_connectivity(isolated_env, monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")
    _patch_transport(monkeypatch, lambda request: httpx.Response(200, json=[]))
    result = CliRunner().invoke(cli, ["doctor", "-o", "json"])
    assert result.exit_code == 0, all_output(result)
    checks = {item["name"]: item["status"] for item in json.loads(result.output)["Data"]["checks"]}
    assert checks["Connectivity"] == "ok"


def test_schema_lists_commands(isolated_env):
    result = CliRunner().invoke(cli, ["schema"])
    assert result.exit_code == 0, all_output(result)
    data = json.loads(result.output)["Data"]
    names = {item["name"] for item in data["commands"]}
    assert {"ags sandbox", "ags template", "ags doctor"} <= names
