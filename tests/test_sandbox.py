import json

import httpx
import pytest

from agentsphere_cli.api.client import AgentSphereClient
from agentsphere_cli.api.sandbox import (
    build_create_payload,
    build_list_params,
    build_resume_payload,
    parse_key_values,
)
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


def test_build_resume_payload():
    assert build_resume_payload() == {"timeout": 300}
    assert build_resume_payload(600) == {"timeout": 600}
    assert build_resume_payload(None) == {}


@pytest.mark.parametrize("timeout", [0, 1296001])
def test_build_resume_payload_rejects_bad_timeout(timeout):
    with pytest.raises(ConfigError):
        build_resume_payload(timeout)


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


def test_build_list_params_includes_all_filters():
    params = build_list_params(
        state="running",
        template_id="tpl-1",
        metadata={"owner": "me", "env": "测试"},
        started_after="2026-01-01T00:00:00Z",
        order="desc",
        limit=20,
        next_token="next-1",
        build_id="build-2",
        sandbox_id="sbx-3",
        name="demo-1",
        template_name="python",
    )
    assert params == {
        "state": "running",
        "template": "tpl-1",
        "metadata": "owner=me&env=%25E6%25B5%258B%25E8%25AF%2595",
        "startedAfter": "2026-01-01T00:00:00Z",
        "order": "desc",
        "limit": 20,
        "nextToken": "next-1",
        "buildID": "build-2",
        "sandboxID": "sbx-3",
        "name": "demo-1",
        "templateName": "python",
    }


def test_build_list_params_includes_default_limit():
    assert build_list_params(metadata={}) == {"limit": 20}


@pytest.mark.parametrize(
    "arguments",
    [
        {"state": "stopped"},
        {"order": "random"},
        {"limit": 0},
        {"limit": 1001},
        {"started_after": "2026-01-01"},
        {"started_after": "2026-01-01T00:00:00"},
        {"started_after": "2026-02-30T00:00:00Z"},
    ],
)
def test_build_list_params_rejects_invalid_filters(arguments):
    with pytest.raises(ConfigError):
        build_list_params(**arguments)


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


def test_list_sandboxes_success():
    captured = {}
    item = {"sandboxID": "sbx-1", "state": "running", "name": "demo"}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["params"] = dict(request.url.params)
        return httpx.Response(200, json=[item], headers={"x-next-token": "next-2"})

    with _mock_client(handler) as client:
        items, next_token = client.list_sandboxes(
            {"state": "running", "metadata": '{"owner":"me"}', "limit": 20}
        )

    assert items == [item]
    assert next_token == "next-2"
    assert captured == {
        "method": "GET",
        "path": "/v2/sandboxes",
        "params": {"state": "running", "metadata": '{"owner":"me"}', "limit": "20"},
    }


def test_list_sandboxes_without_next_token():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[])

    with _mock_client(handler) as client:
        assert client.list_sandboxes() == ([], None)


def test_list_sandboxes_api_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            403,
            json={"message": "access denied", "error_code": "AgentSphere.0203"},
        )

    with _mock_client(handler) as client:
        with pytest.raises(ApiError) as e:
            client.list_sandboxes()
    assert "403" in e.value.message
    assert "access denied" in e.value.message
    assert "AgentSphere.0203" in e.value.message


def test_list_sandboxes_rejects_non_array_response():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"items": []})

    with _mock_client(handler) as client:
        with pytest.raises(ApiError, match="应为沙箱数组"):
            client.list_sandboxes()


def test_delete_sandbox_success():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["url"] = str(request.url)
        captured["body"] = request.content
        return httpx.Response(204)

    with _mock_client(handler) as client:
        assert client.delete_sandbox("sbx-1") is None

    assert captured == {
        "method": "DELETE",
        "url": "https://agentsandbox.cn-north-4.myhuaweicloud.com/sandboxes/sbx-1",
        "body": b"",
    }


def test_delete_sandbox_not_found():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            404,
            json={"code": 404, "message": "sandbox not found", "error_code": "AgentSphere.0203"},
        )

    with _mock_client(handler) as client:
        with pytest.raises(ApiError) as e:
            client.delete_sandbox("missing")
    assert e.value.status_code == 404
    assert "sandbox not found" in e.value.message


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


@pytest.mark.parametrize("status_code", [200, 201])
def test_resume_sandbox_success(status_code):
    captured = {}
    response = {
        "templateID": "tpl-123",
        "sandboxID": "sbx-1",
        "clientID": "client-1",
        "envdAccessToken": "envd-token",
        "trafficAccessToken": "traffic-token",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["url"] = str(request.url)
        captured["body"] = request.content
        return httpx.Response(status_code, json=response)

    with _mock_client(handler) as client:
        result = client.resume_sandbox("sbx-1", timeout=600)

    assert result == response
    assert captured == {
        "method": "POST",
        "url": "https://agentsandbox.cn-north-4.myhuaweicloud.com/v2/sandboxes/sbx-1/connect",
        "body": b'{"timeout":600}',
    }


def test_resume_sandbox_without_timeout_omits_body():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = request.content
        return httpx.Response(200, json={"sandboxID": "sbx-1"})

    with _mock_client(handler) as client:
        assert client.resume_sandbox("sbx-1") == {"sandboxID": "sbx-1"}
    assert captured["body"] == b""


def test_resume_sandbox_api_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            404,
            json={"code": 404, "message": "sandbox not found", "error_code": "AgentSphere.0203"},
        )

    with _mock_client(handler) as client:
        with pytest.raises(ApiError) as e:
            client.resume_sandbox("missing")
    assert "sandbox not found" in e.value.message
    assert e.value.status_code == 404


@pytest.mark.parametrize("body", [b"not json", b"[]"])
def test_resume_sandbox_rejects_invalid_response(body):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(201, content=body)

    with _mock_client(handler) as client:
        with pytest.raises(ApiError, match="恢复沙箱成功"):
            client.resume_sandbox("sbx-1")
