import httpx

from .. import __version__
from ..errors import ApiError


def _default_headers(api_key: str) -> dict:
    return {
        "X-API-Key": api_key,
        "User-Agent": f"agentsphere-cli/{__version__}",
    }


def _parse_error(resp: httpx.Response) -> ApiError:
    try:
        body = resp.json()
    except ValueError:
        body = {}
    message = body.get("message") or resp.text or resp.reason_phrase
    error_code = body.get("error_code")
    status = resp.status_code
    prefix = f"HTTP {status}"
    if error_code:
        prefix = f"{prefix} ({error_code})"
    return ApiError(f"{prefix}: {message}", status_code=status, error_code=error_code)


class AgentSphereClient:
    def __init__(self, api_url: str, api_key: str, timeout: float = 30.0, transport=None):
        self.api_url = api_url.rstrip("/")
        self._client = httpx.Client(
            base_url=self.api_url,
            headers=_default_headers(api_key),
            timeout=timeout,
            transport=transport,
            trust_env=False,
        )

    def close(self):
        self._client.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    def create_sandbox(self, payload: dict) -> dict:
        try:
            resp = self._client.post("/sandboxes", json=payload)
        except httpx.HTTPError as e:
            raise ApiError(f"请求 AgentSphere API 失败: {e}") from e
        if resp.status_code == 201:
            return resp.json()
        raise _parse_error(resp)

    def list_sandboxes(self, params: dict | None = None) -> tuple[list[dict], str | None]:
        try:
            resp = self._client.get("/v2/sandboxes", params=params)
        except httpx.HTTPError as e:
            raise ApiError(f"请求 AgentSphere API 失败: {e}") from e
        if resp.status_code != 200:
            raise _parse_error(resp)
        try:
            items = resp.json()
        except ValueError as e:
            raise ApiError("查询沙箱列表成功，但响应不是有效的 JSON") from e
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            raise ApiError("查询沙箱列表成功，但响应格式异常：应为沙箱数组")
        next_token = resp.headers.get("x-next-token") or None
        return items, next_token

    def pause_sandbox(self, sandbox_id: str, memory: bool | None = None) -> None:
        payload = {"memory": memory} if memory is not None else None
        timeout = httpx.Timeout(300.0, connect=10.0)
        try:
            resp = self._client.post(
                f"/sandboxes/{sandbox_id}/pause", json=payload, timeout=timeout
            )
        except httpx.HTTPError as e:
            raise ApiError(f"请求 AgentSphere API 失败: {e}") from e
        if resp.status_code == 204:
            return
        raise _parse_error(resp)

    def resume_sandbox(self, sandbox_id: str, timeout: int | None = None) -> dict:
        payload = {"timeout": timeout} if timeout is not None else None
        timeout_config = httpx.Timeout(300.0, connect=10.0)
        try:
            resp = self._client.post(
                f"/v2/sandboxes/{sandbox_id}/connect",
                json=payload,
                timeout=timeout_config,
            )
        except httpx.HTTPError as e:
            raise ApiError(f"请求 AgentSphere API 失败: {e}") from e
        if resp.status_code not in {200, 201}:
            raise _parse_error(resp)
        try:
            result = resp.json()
        except ValueError as e:
            raise ApiError("恢复沙箱成功，但响应不是有效的 JSON") from e
        if not isinstance(result, dict):
            raise ApiError("恢复沙箱成功，但响应格式异常：应为 JSON 对象")
        return result

    def delete_sandbox(self, sandbox_id: str) -> None:
        try:
            resp = self._client.delete(f"/sandboxes/{sandbox_id}")
        except httpx.HTTPError as e:
            raise ApiError(f"请求 AgentSphere API 失败: {e}") from e
        if resp.status_code == 204:
            return
        raise _parse_error(resp)
