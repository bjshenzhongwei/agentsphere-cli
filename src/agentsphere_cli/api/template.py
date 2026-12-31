import json
import sys
from pathlib import Path

from ..errors import ConfigError

MAX_STORAGE_MOUNTS = 5


def load_json_object(value: str, option_name: str) -> dict:
    source = value
    try:
        if value == "-":
            source = sys.stdin.read()
        elif value.startswith("@"):
            source = Path(value[1:]).read_text(encoding="utf-8")
    except OSError as e:
        raise ConfigError(f"无法读取 {option_name} 文件 “{value[1:]}”: {e}") from e
    try:
        result = json.loads(source)
    except json.JSONDecodeError as e:
        raise ConfigError(f"{option_name} 不是有效 JSON: {e}") from e
    if not isinstance(result, dict):
        raise ConfigError(f"{option_name} 必须是 JSON 对象")
    return result


def _require_absolute_mount_dir(value: str | None, group: str) -> str | None:
    if value is None:
        return None
    if not value.startswith("/"):
        raise ConfigError(f"{group} 的挂载目录必须是 Linux 绝对路径，当前为 “{value}”")
    return value


def build_obs_mount(
    bucket: str | None,
    bucket_path: str | None,
    mount_dir: str | None,
    read_only: bool,
) -> dict | None:
    requested = any((bucket, bucket_path, mount_dir, read_only))
    if not requested:
        return None
    if not bucket:
        raise ConfigError("OBS 挂载需要 --obs-bucket")
    mount_dir = _require_absolute_mount_dir(mount_dir, "OBS 挂载")
    if not mount_dir:
        raise ConfigError("OBS 挂载需要 --obs-mount-dir")
    mount = {"bucket": bucket, "mountDir": mount_dir}
    if bucket_path is not None:
        mount["bucketPath"] = bucket_path
    if read_only:
        mount["readOnly"] = True
    return mount


def build_sfs_turbo_mount(
    sfs_turbo_id: str | None,
    share_root: str | None,
    share_path: str | None,
    mount_dir: str | None,
    read_only: bool,
    with_session_credential: bool,
) -> dict | None:
    requested = any(
        (
            sfs_turbo_id,
            share_root,
            share_path,
            mount_dir,
            read_only,
            with_session_credential,
        )
    )
    if not requested:
        return None
    if not sfs_turbo_id:
        raise ConfigError("SFS Turbo 挂载需要 --sfs-turbo-id")
    mount_dir = _require_absolute_mount_dir(mount_dir, "SFS Turbo 挂载")
    if not mount_dir:
        raise ConfigError("SFS Turbo 挂载需要 --sfs-mount-dir")
    mount = {"sfsTurboId": sfs_turbo_id, "mountDir": mount_dir}
    values = {
        "shareRoot": share_root,
        "sharePath": share_path,
    }
    mount.update({key: value for key, value in values.items() if value is not None})
    if read_only:
        mount["readOnly"] = True
    if with_session_credential:
        mount["withSessionCredential"] = True
    return mount


def apply_storage_configuration(
    payload: dict,
    obs_mount: dict | None,
    sfs_turbo_mount: dict | None,
    session_storage_mount_dir: str | None,
) -> None:
    current = payload.get("storageConfig")
    if current is not None and not isinstance(current, dict):
        raise ConfigError("storageConfig 必须是 JSON 对象")
    storage = dict(current or {})

    for key, addition in (
        ("obsMounts", obs_mount),
        ("sfsTurboMounts", sfs_turbo_mount),
    ):
        if addition is None:
            continue
        existing = storage.get(key, [])
        if not isinstance(existing, list) or not all(
            isinstance(item, dict) for item in existing
        ):
            raise ConfigError(f"storageConfig.{key} 必须是对象数组")
        combined = [*existing, addition]
        if len(combined) > MAX_STORAGE_MOUNTS:
            raise ConfigError(
                f"storageConfig.{key} 最多 {MAX_STORAGE_MOUNTS} 条，当前 {len(combined)} 条"
            )
        storage[key] = combined

    if storage:
        payload["storageConfig"] = storage
    else:
        payload.pop("storageConfig", None)

    if session_storage_mount_dir is not None:
        session_storage_mount_dir = _require_absolute_mount_dir(
            session_storage_mount_dir, "会话存储"
        )
        current_session = payload.get("sessionStorageConfig")
        if current_session is not None and not isinstance(current_session, dict):
            raise ConfigError("sessionStorageConfig 必须是 JSON 对象")
        payload["sessionStorageConfig"] = {
            **(current_session or {}),
            "mountDir": session_storage_mount_dir,
        }


def apply_network_configuration(
    payload: dict,
    network_mode: str | None,
    target_project_id: str | None,
    target_vpc_id: str | None,
    target_subnet_id: str | None,
    target_security_group_ids,
) -> None:
    explicit_network = any(
        (
            network_mode is not None,
            target_project_id is not None,
            target_vpc_id is not None,
            target_subnet_id is not None,
            bool(target_security_group_ids),
        )
    )
    if explicit_network:
        current = payload.get("networkConfiguration")
        if current is not None and not isinstance(current, dict):
            raise ConfigError("networkConfiguration 必须是 JSON 对象")
        network = dict(current or {})
        values = {
            "networkMode": network_mode,
            "targetProjectId": target_project_id,
            "targetVpcId": target_vpc_id,
            "targetSubnetId": target_subnet_id,
        }
        network.update({key: value for key, value in values.items() if value is not None})
        if target_security_group_ids:
            network["targetSecurityGroupIds"] = list(target_security_group_ids)
        payload["networkConfiguration"] = network

    storage = payload.get("storageConfig") or {}
    if storage.get("sfsTurboMounts"):
        network = payload.get("networkConfiguration")
        if not isinstance(network, dict) or network.get("networkMode") != "private":
            raise ConfigError("挂载 SFS Turbo 时 networkConfiguration.networkMode 必须为 private")

    network = payload.get("networkConfiguration")
    if isinstance(network, dict):
        mode = network.get("networkMode")
        target_fields = (
            "targetProjectId",
            "targetVpcId",
            "targetSubnetId",
            "targetSecurityGroupIds",
        )
        if mode not in {"public", "private"}:
            raise ConfigError("networkConfiguration.networkMode 必须是 public 或 private")
        if mode == "private":
            missing = [
                field
                for field in ("targetProjectId", "targetVpcId", "targetSubnetId")
                if not network.get(field)
            ]
            if missing:
                raise ConfigError(f"私网配置缺少字段: {', '.join(missing)}")
        elif any(network.get(field) for field in target_fields):
            raise ConfigError("public 网络模式不能配置私网目标字段")
