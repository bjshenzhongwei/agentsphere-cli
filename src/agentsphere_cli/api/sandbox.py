import re
import urllib.parse
from datetime import datetime

from ..errors import ConfigError

KEY_VALUE_RE = re.compile(r"^([^=\s]+)=(.*)$", re.DOTALL)
SANDBOX_NAME_RE = re.compile(r"^[a-z](?:[a-z0-9-]*[a-z0-9])?$")
RFC3339_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:[Zz]|[+-]\d{2}:\d{2})$"
)
MAX_TIMEOUT = 1296000
MAX_METADATA_ITEMS = 100
MAX_ENV_ITEMS = 50
DEFAULT_LIST_LIMIT = 20
DEFAULT_RESUME_TIMEOUT = 300


def parse_key_values(items, option_name: str, max_items: int | None = None) -> dict:
    result = {}
    for item in items:
        m = KEY_VALUE_RE.match(item)
        if not m:
            raise ConfigError(f"{option_name} 参数格式非法 “{item}”：应为 KEY=VALUE")
        key, value = m.group(1), m.group(2)
        if key in result:
            raise ConfigError(f"{option_name} 存在重复的键 “{key}”")
        result[key] = value
    if max_items is not None and len(result) > max_items:
        raise ConfigError(f"{option_name} 最多 {max_items} 条，当前 {len(result)} 条")
    return result


def validate_sandbox_name(name: str) -> str:
    if not name:
        raise ConfigError("沙箱名称不能为空")
    if len(name) > 56:
        raise ConfigError("沙箱名称最长 56 个字符")
    if not SANDBOX_NAME_RE.match(name):
        raise ConfigError(
            f"沙箱名称 “{name}” 非法：需以小写字母开头，以小写字母或数字结尾，"
            "仅支持小写字母、数字和连字符"
        )
    return name


def build_create_payload(
    template_id: str,
    timeout: int | None = None,
    auto_pause: bool | None = None,
    name: str | None = None,
    env_vars: dict | None = None,
    metadata: dict | None = None,
) -> dict:
    if not template_id:
        raise ConfigError("缺少模板 ID：请通过 --template 指定")
    payload = {"templateID": template_id}
    if timeout is not None:
        if not 1 <= timeout <= MAX_TIMEOUT:
            raise ConfigError(f"timeout 需在 1-{MAX_TIMEOUT} 秒之间，当前 {timeout}")
        payload["timeout"] = timeout
    if auto_pause is not None:
        payload["autoPause"] = auto_pause
    if name is not None:
        payload["name"] = validate_sandbox_name(name)
    if env_vars:
        payload["envVars"] = env_vars
    if metadata:
        payload["metadata"] = metadata
    return payload


def build_resume_payload(timeout: int | None = DEFAULT_RESUME_TIMEOUT) -> dict:
    if timeout is None:
        return {}
    if not 1 <= timeout <= MAX_TIMEOUT:
        raise ConfigError(f"timeout 需在 1-{MAX_TIMEOUT} 秒之间，当前 {timeout}")
    return {"timeout": timeout}


def build_list_params(
    *,
    state: str | None = None,
    template_id: str | None = None,
    metadata: dict[str, str] | None = None,
    started_after: str | None = None,
    order: str | None = None,
    limit: int = DEFAULT_LIST_LIMIT,
    next_token: str | None = None,
    build_id: str | None = None,
    sandbox_id: str | None = None,
    name: str | None = None,
    template_name: str | None = None,
) -> dict:
    if state is not None and state not in {"running", "paused"}:
        raise ConfigError(f"state 只能是 running 或 paused，当前为 “{state}”")
    if order is not None and order not in {"asc", "desc"}:
        raise ConfigError(f"order 只能是 asc 或 desc，当前为 “{order}”")
    if not 1 <= limit <= 1000:
        raise ConfigError(f"limit 需在 1-1000 之间，当前 {limit}")
    if started_after is not None:
        if not RFC3339_RE.match(started_after):
            raise ConfigError(
                f"startedAfter 时间 “{started_after}” 非法：应为 RFC3339，例如 2026-01-01T00:00:00Z"
            )
        normalized = (
            started_after[:-1] + "+00:00"
            if started_after[-1] in "Zz"
            else started_after
        )
        try:
            datetime.fromisoformat(normalized)
        except ValueError as e:
            raise ConfigError(f"startedAfter 时间 “{started_after}” 不是有效日期时间") from e

    filters = {
        "state": state,
        "template": template_id,
        "startedAfter": started_after,
        "order": order,
        "limit": limit,
        "nextToken": next_token,
        "buildID": build_id,
        "sandboxID": sandbox_id,
        "name": name,
        "templateName": template_name,
    }
    params = {key: value for key, value in filters.items() if value is not None}
    if metadata:
        quoted = {
            urllib.parse.quote(key): urllib.parse.quote(value)
            for key, value in metadata.items()
        }
        params["metadata"] = urllib.parse.urlencode(quoted)
    return params
