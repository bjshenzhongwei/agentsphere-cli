import json

import httpx
import pytest

from agentsphere_cli.api.client import AgentSphereClient
from agentsphere_cli.api.sandbox import build_create_payload, parse_key_values
from agentsphere_cli.errors import ApiError, ConfigError

CREATE_RESPONSE = {
    "templateID": "tpl-123",
    "sandboxID": "sbx-abc",
    "alias": "test",
    "clientID": "client-1",
    "envdVersion": "1.0.0",
    "envdAccessToken": "envd-token",
    "trafficAccessToken": "traffic-token",
    "domain": "example.com",
}


def test_build_create_payload_minimal():
    assert build_create_payload("tpl-1") == {"templateID": "tpl-1"}


def test_build_create_payload_full():
    payload = build_create_payload(
        template_id="tpl-1:build-2",
        timeout=300,
        auto_pause=True,
        name="my-sandbox",
        env_vars={"A": "1"},
        metadata={"owner": "me"},
    )
    assert payload == {
        "templateID": "tpl-1:build-2",
        "timeout": 300,
        "autoPause": True,
        "name": "my-sandbox",
        "envVars": {"A": "1"},
        "metadata": {"owner": "me"},
    }


def test_build_create_payload_rejects_missing_template():
    with pytest.raises(ConfigError):
        build_create_payload("")


def test_build_create_payload_rejects_bad_timeout():
    with pytest.raises(ConfigError):
        build_create_payload("tpl-1", timeout=0)
    with pytest.raises(ConfigError):
        build_create_payload("tpl-1", timeout=1296001)


@pytest.mark.parametrize(
    "name",
    ["valid-name-1", "a", "ab-cd-ef"],
)
def test_build_create_payload_accepts_valid_names(name):
    assert build_create_payload("tpl-1", name=name)["name"] == name


@pytest.mark.parametrize(
    "name",
    ["", "Aupper", "-leading", "trailing-", "has space", "x" * 57, "中文"],
)
def test_build_create_payload_rejects_invalid_names(name):
    with pytest.raises(ConfigError):
        build_create_payload("tpl-1", name=name)


def test_parse_key_values():
    assert parse_key_values(["A=1", "B=x=y"], "--env", 50) == {"A": "1", "B": "x=y"}


def test_parse_key_values_rejects_bad_format():
    with pytest.raises(ConfigError):
        parse_key_values(["no-equal-sign"], "--env", 50)


def test_parse_key_values_rejects_duplicate():
    with pytest.raises(ConfigError):
        parse_key_values(["A=1", "A=2"], "--env", 50)


def test_parse_key_values_rejects_too_many():
    with pytest.raises(ConfigError):
        parse_key_values([f"K{i}=v" for i in range(51)], "--env", 50)


def _mock_client(handler):
    transport = httpx.MockTransport(handler)
    return AgentSphereClient(
        "https://agentsandbox.cn-north-4.myhuaweicloud.com",
        "test-key",
        transport=transport,
    )


def test_create_sandbox_success():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["api_key"] = request.headers.get("X-API-Key")
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json=CREATE_RESPONSE)

    with _mock_client(handler) as client:
        result = client.create_sandbox({"templateID": "tpl-123"})

    assert result == CREATE_RESPONSE
    assert captured["url"] == "https://agentsandbox.cn-north-4.myhuaweicloud.com/sandboxes"
    assert captured["api_key"] == "test-key"
    assert captured["body"] == {"templateID": "tpl-123"}


def test_create_sandbox_api_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            404,
            json={"code": 404, "message": "template not found", "error_code": "AgentSphere.0203"},
        )

    with _mock_client(handler) as client:
        with pytest.raises(ApiError) as e:
            client.create_sandbox({"templateID": "missing"})
    assert "template not found" in e.value.message
    assert "AgentSphere.0203" in e.value.message
    assert e.value.status_code == 404


def test_create_sandbox_error_without_json_body():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="boom")

    with _mock_client(handler) as client:
        with pytest.raises(ApiError) as e:
            client.create_sandbox({"templateID": "tpl"})
    assert "500" in e.value.message


def test_pause_sandbox_success():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["url"] = str(request.url)
        captured["body"] = request.content
        return httpx.Response(204)

    with _mock_client(handler) as client:
        assert client.pause_sandbox("sbx-1") is None

    assert captured["method"] == "POST"
    assert captured["url"].endswith("/sandboxes/sbx-1/pause")
    assert captured["body"] == b""


@pytest.mark.parametrize(
    "memory,expected_body",
    [
        (True, b'{"memory":true}'),
        (False, b'{"memory":false}'),
        (None, b""),
    ],
)
def test_pause_sandbox_memory_body(memory, expected_body):
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = request.content
        return httpx.Response(204)

    with _mock_client(handler) as client:
        client.pause_sandbox("sbx-1", memory=memory)
    assert captured["body"] == expected_body


def test_pause_sandbox_not_found():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            404,
            json={"code": 404, "message": "sandbox not found", "error_code": "AgentSphere.0203"},
        )

    with _mock_client(handler) as client:
        with pytest.raises(ApiError) as e:
            client.pause_sandbox("missing")
    assert "sandbox not found" in e.value.message


def test_pause_sandbox_state_conflict():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            409,
            json={"code": 409, "message": "sandbox is not in running state"},
        )

    with _mock_client(handler) as client:
        with pytest.raises(ApiError) as e:
            client.pause_sandbox("sbx-1")
    assert "409" in e.value.message
    assert "sandbox is not in running state" in e.value.message
