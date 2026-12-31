import json
import re

from . import __version__
from .errors import CliError, EXIT_ERROR, EXIT_INVALID_CONFIG

_TOKEN = r"[A-Za-z_][A-Za-z0-9_]*"
_SEGMENT_RE = re.compile(rf"^(?:\.(?P<key>{_TOKEN})|(?P<index>\[\d+\]))")


def build_envelope(command: str, data, warnings: list | None = None) -> dict:
    return {
        "Meta": {
            "Command": command,
            "Version": __version__,
            "Channel": "stable",
        },
        "Warnings": warnings or [],
        "Data": data,
    }


def query_json(data, expr: str):
    if expr is None:
        return data
    expr = expr.strip()
    if not expr:
        return data
    if not expr.startswith("."):
        raise CliError(
            f"不支持的 --jq 表达式 “{expr}”：目前仅支持点路径（如 .Data.sandboxID 或 .Data.items[0].name）",
            exit_code=EXIT_INVALID_CONFIG,
        )
    current = data
    rest = expr
    while rest:
        m = _SEGMENT_RE.match(rest)
        if not m:
            raise CliError(
                f"不支持的 --jq 表达式 “{expr}”：目前仅支持点路径（如 .Data.sandboxID 或 .Data.items[0].name）",
                exit_code=EXIT_INVALID_CONFIG,
            )
        if m.group("key") is not None:
            if not isinstance(current, dict):
                raise CliError(f"--jq 表达式 “{expr}” 与数据结构不匹配", exit_code=EXIT_ERROR)
            current = current.get(m.group("key"))
        else:
            if not isinstance(current, list):
                raise CliError(f"--jq 表达式 “{expr}” 与数据结构不匹配", exit_code=EXIT_ERROR)
            idx = int(m.group("index")[1:-1])
            current = current[idx] if idx < len(current) else None
        if current is None:
            raise CliError(f"--jq 表达式 “{expr}” 未匹配到任何结果", exit_code=EXIT_ERROR)
        rest = rest[m.end():]
    return current


def emit_json(envelope: dict, jq_expr: str | None = None) -> None:
    result = query_json(envelope, jq_expr)
    if jq_expr and isinstance(result, str):
        print(result)
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))


def emit_ndjson(record: dict) -> None:
    print(json.dumps(record, ensure_ascii=False, separators=(",", ":")), flush=True)
