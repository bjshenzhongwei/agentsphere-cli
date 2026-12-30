import re

from ..errors import ConfigError

KEY_VALUE_RE = re.compile(r"^([^=\s]+)=(.*)$", re.DOTALL)
SANDBOX_NAME_RE = re.compile(r"^[a-z](?:[a-z0-9-]*[a-z0-9])?$")
MAX_TIMEOUT = 1296000
MAX_METADATA_ITEMS = 100
MAX_ENV_ITEMS = 50


def parse_key_values(items, option_name: str, max_items: int) -> dict:
    result = {}
    for item in items:
        m = KEY_VALUE_RE.match(item)
        if not m:
            raise ConfigError(f"{option_name} 参数格式非法 “{item}”：应为 KEY=VALUE")
        key, value = m.group(1), m.group(2)
        if key in result:
            raise ConfigError(f"{option_name} 存在重复的键 “{key}”")
        result[key] = value
    if len(result) > max_items:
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
