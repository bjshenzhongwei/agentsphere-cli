import json
import sys
import types
from types import SimpleNamespace

import pytest
from click.testing import CliRunner

from agentsphere_cli.main import cli
from test_cli import all_output, isolated_env


class FakeCommands:
    def __init__(self):
        self.calls = []

    def run(self, command, **kwargs):
        self.calls.append((command, kwargs))
        if kwargs.get("on_stdout"):
            kwargs["on_stdout"]("hello\n")
        if kwargs.get("on_stderr"):
            kwargs["on_stderr"]("warning\n")
        return SimpleNamespace(stdout="hello\n", stderr="warning\n", exit_code=0)


class FakeFiles:
    def __init__(self):
        self.data = {"/remote.txt": b"remote data"}
        self.user = None

    def write(self, path, data, user=None):
        self.data[path] = data
        self.user = user
        return SimpleNamespace(path=path)

    def read(self, path, format="text", user=None):
        self.user = user
        assert format == "bytes"
        return self.data[path]


class FakeSandbox:
    instances = []
    commands = FakeCommands()
    files = FakeFiles()

    @classmethod
    def connect(cls, sandbox_id, **kwargs):
        cls.connect_call = (sandbox_id, kwargs)
        return cls()


@pytest.fixture
def remote_env(monkeypatch):
    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")
    monkeypatch.setenv("AGENTSPHERE_SANDBOX_URL", "https://gw.example.com")
    monkeypatch.setitem(sys.modules, "agentsphere_e2b_patch", types.ModuleType("patch"))
    FakeSandbox.commands = FakeCommands()
    FakeSandbox.files = FakeFiles()
    monkeypatch.setattr("e2b.Sandbox", FakeSandbox)


def test_sandbox_exec_json(remote_env):
    runner = CliRunner()
    result = runner.invoke(
        cli,
        [
            "sandbox",
            "exec",
            "sbx-1",
            "--env",
            "A=1",
            "--timeout",
            "30",
            "-o",
            "json",
            "--",
            "echo",
            "hello",
        ],
    )
    assert result.exit_code == 0, all_output(result)
    data = json.loads(result.output)["Data"]
    assert data["stdout"] == "hello\n"
    command, kwargs = FakeSandbox.commands.calls[0]
    assert command == "echo hello"
    assert kwargs["envs"] == {"A": "1"}
    assert kwargs["timeout"] == 30


def test_sandbox_exec_streams_ndjson(remote_env):
    result = CliRunner().invoke(
        cli, ["sandbox", "exec", "sbx-1", "--stream", "-o", "ndjson", "--", "echo", "x"]
    )
    assert result.exit_code == 0, all_output(result)
    events = [json.loads(line) for line in result.output.splitlines()]
    assert events == [
        {"event": "stdout", "data": "hello\n"},
        {"event": "stderr", "data": "warning\n"},
        {"event": "exit", "exitCode": 0},
    ]


def test_sandbox_file_upload_and_download(tmp_path, remote_env):
    local = tmp_path / "local.bin"
    local.write_bytes(b"\x00\x01payload")
    runner = CliRunner()
    uploaded = runner.invoke(
        cli,
        ["sandbox", "file", "upload", "sbx-1", str(local), "/remote.bin", "-o", "json"],
    )
    assert uploaded.exit_code == 0, all_output(uploaded)
    assert FakeSandbox.files.data["/remote.bin"] == b"\x00\x01payload"

    destination = tmp_path / "download.bin"
    downloaded = runner.invoke(
        cli,
        [
            "sandbox",
            "file",
            "download",
            "sbx-1",
            "/remote.bin",
            str(destination),
        ],
    )
    assert downloaded.exit_code == 0, all_output(downloaded)
    assert destination.read_bytes() == b"\x00\x01payload"


class FakeResult:
    def model_dump(self, mode=None):
        return {"text": "42", "json": None}


class FakeCodeSandbox:
    @classmethod
    def connect(cls, sandbox_id, **kwargs):
        cls.connect_call = (sandbox_id, kwargs)
        return cls()

    def run_code(self, code, **kwargs):
        self.call = (code, kwargs)
        return SimpleNamespace(
            logs=SimpleNamespace(stdout=["line\n"], stderr=[]),
            results=[FakeResult()],
            error=None,
        )


def test_sandbox_code_run(remote_env, monkeypatch):
    monkeypatch.setattr("e2b_code_interpreter.Sandbox", FakeCodeSandbox)
    result = CliRunner().invoke(
        cli,
        ["sandbox", "code", "run", "sbx-1", "-l", "python", "-c", "print(42)", "-o", "json"],
    )
    assert result.exit_code == 0, all_output(result)
    data = json.loads(result.output)["Data"]
    assert data["stdout"] == ["line\n"]
    assert data["results"][0]["text"] == "42"
