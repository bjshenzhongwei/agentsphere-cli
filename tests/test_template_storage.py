import json

import httpx
import pytest
from click.testing import CliRunner

from agentsphere_cli.api.template import (
    apply_storage_configuration,
    build_obs_mount,
    build_sfs_turbo_mount,
)
from agentsphere_cli.errors import ConfigError
from agentsphere_cli.main import cli
from test_cli import _patch_transport, all_output, isolated_env


def _set_env(monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")


def test_build_obs_and_sfs_mounts():
    obs = build_obs_mount(
        bucket="data-bucket",
        bucket_path="/datasets",
        mount_dir="/mnt/data",
        read_only=True,
    )
    sfs = build_sfs_turbo_mount(
        sfs_turbo_id="sfs-1",
        share_root="/share",
        share_path="/project",
        mount_dir="/mnt/shared",
        read_only=False,
        with_session_credential=True,
    )
    assert obs == {
        "bucket": "data-bucket",
        "bucketPath": "/datasets",
        "mountDir": "/mnt/data",
        "readOnly": True,
    }
    assert sfs == {
        "sfsTurboId": "sfs-1",
        "shareRoot": "/share",
        "sharePath": "/project",
        "mountDir": "/mnt/shared",
        "withSessionCredential": True,
    }


@pytest.mark.parametrize(
    "values,expected",
    [
        ((None, None, "/mnt/data", False), "--obs-bucket"),
        (("data", None, "relative", False), "绝对路径"),
        (("data", None, None, False), "--obs-mount-dir"),
    ],
)
def test_obs_mount_validation(values, expected):
    with pytest.raises(ConfigError, match=expected):
        build_obs_mount(*values)


def test_storage_mount_limit_includes_request_mounts():
    payload = {
        "storageConfig": {
            "obsMounts": [
                {"bucket": f"bucket-{index}", "mountDir": f"/mnt/{index}"}
                for index in range(5)
            ]
        }
    }
    with pytest.raises(ConfigError, match="最多 5 条"):
        apply_storage_configuration(
            payload,
            {"bucket": "extra", "mountDir": "/mnt/extra"},
            None,
            None,
        )


def test_template_create_with_obs_and_session_storage(isolated_env, monkeypatch):
    _set_env(monkeypatch)
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v3/templates":
            return httpx.Response(202, json={"templateID": "tpl-1", "buildID": "build-1"})
        captured["body"] = json.loads(request.content)
        return httpx.Response(202)

    _patch_transport(monkeypatch, handler)
    runner = CliRunner()
    result = runner.invoke(
        cli,
        [
            "template",
            "create",
            "--name",
            "stored-template",
            "--from-image",
            "image:1",
            "--obs-bucket",
            "data-bucket",
            "--obs-bucket-path",
            "/datasets",
            "--obs-mount-dir",
            "/mnt/data",
            "--obs-read-only",
            "--session-storage-mount-dir",
            "/workspace/session",
        ],
    )
    assert result.exit_code == 0, all_output(result)
    assert captured["body"]["storageConfig"] == {
        "obsMounts": [
            {
                "bucket": "data-bucket",
                "bucketPath": "/datasets",
                "mountDir": "/mnt/data",
                "readOnly": True,
            }
        ]
    }
    assert captured["body"]["sessionStorageConfig"] == {
        "mountDir": "/workspace/session"
    }


def test_template_build_with_sfs_turbo_and_private_network(isolated_env, monkeypatch):
    _set_env(monkeypatch)
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(202)

    _patch_transport(monkeypatch, handler)
    result = CliRunner().invoke(
        cli,
        [
            "template",
            "build",
            "tpl-1",
            "build-1",
            "--from-image",
            "image:1",
            "--sfs-turbo-id",
            "sfs-1",
            "--sfs-share-root",
            "/share",
            "--sfs-share-path",
            "/project",
            "--sfs-mount-dir",
            "/mnt/shared",
            "--sfs-with-session-credential",
            "--network-mode",
            "private",
            "--target-project-id",
            "project-1",
            "--target-vpc-id",
            "vpc-1",
            "--target-subnet-id",
            "subnet-1",
            "--target-security-group-id",
            "sg-1",
        ],
    )
    assert result.exit_code == 0, all_output(result)
    assert captured["body"]["storageConfig"] == {
        "sfsTurboMounts": [
            {
                "sfsTurboId": "sfs-1",
                "shareRoot": "/share",
                "sharePath": "/project",
                "mountDir": "/mnt/shared",
                "withSessionCredential": True,
            }
        ]
    }
    assert captured["body"]["networkConfiguration"] == {
        "networkMode": "private",
        "targetProjectId": "project-1",
        "targetVpcId": "vpc-1",
        "targetSubnetId": "subnet-1",
        "targetSecurityGroupIds": ["sg-1"],
    }


def test_sfs_mount_requires_private_network(isolated_env, monkeypatch):
    _set_env(monkeypatch)
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(202)

    _patch_transport(monkeypatch, handler)
    result = CliRunner().invoke(
        cli,
        [
            "template",
            "build",
            "tpl-1",
            "build-1",
            "--from-image",
            "image:1",
            "--sfs-turbo-id",
            "sfs-1",
            "--sfs-mount-dir",
            "/mnt/shared",
        ],
    )
    assert result.exit_code == 2, all_output(result)
    assert "networkMode" in all_output(result)
    assert calls == []


def test_request_storage_and_explicit_obs_mounts_are_combined(
    tmp_path, isolated_env, monkeypatch
):
    _set_env(monkeypatch)
    request_file = tmp_path / "request.json"
    request_file.write_text(
        json.dumps(
            {
                "fromImage": "image:1",
                "storageConfig": {
                    "obsMounts": [{"bucket": "one", "mountDir": "/mnt/one"}]
                },
            }
        )
    )
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(202)

    _patch_transport(monkeypatch, handler)
    result = CliRunner().invoke(
        cli,
        [
            "template",
            "build",
            "tpl-1",
            "build-1",
            "--request",
            f"@{request_file}",
            "--obs-bucket",
            "two",
            "--obs-mount-dir",
            "/mnt/two",
        ],
    )
    assert result.exit_code == 0, all_output(result)
    assert captured["body"]["storageConfig"]["obsMounts"] == [
        {"bucket": "one", "mountDir": "/mnt/one"},
        {"bucket": "two", "mountDir": "/mnt/two"},
    ]
