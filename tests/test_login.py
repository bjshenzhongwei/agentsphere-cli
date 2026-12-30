import pytest
from click.testing import CliRunner

from agentsphere_cli.main import cli
from test_cli import all_output


class FakeHandle:
    def __init__(self, chunks, events, sink):
        self.pid = 1
        self._chunks = chunks
        self._events = events
        self._sink = sink
        self.killed = False

    def __iter__(self):
        import time

        for chunk in self._chunks:
            if isinstance(chunk, Exception):
                raise chunk
            yield (None, None, chunk)
        deadline = time.time() + 10
        while not self._sink and time.time() < deadline:
            time.sleep(0.02)
        self._events["finished"] = True

    def kill(self):
        self.killed = True


class FakePty:
    def __init__(self, handle, events, sink):
        self._handle = handle
        self._events = events
        self.stdin = sink
        self.create_kwargs = None
        self.resized = []

    def create(self, size=None, user=None, cwd=None, timeout=None):
        self.create_kwargs = {
            "size": size,
            "user": user,
            "cwd": cwd,
            "timeout": timeout,
        }
        return self._handle

    def resize(self, pid, size):
        self.resized.append((pid, size))

    def send_stdin(self, pid, data):
        self.stdin.append((pid, data))


class FakeSandbox:
    current = None

    def __init__(self, pty):
        self.pty = pty

    @classmethod
    def connect(cls, sandbox_id, **kwargs):
        cls.connect_kwargs = {"sandbox_id": sandbox_id, **kwargs}
        return cls.current


@pytest.fixture
def login_env(monkeypatch):
    import sys
    import types

    monkeypatch.setenv("AGENTSPHERE_API_KEY", "k")
    monkeypatch.setenv("AGENTSPHERE_API_URL", "https://agentsandbox.example.com")
    monkeypatch.setenv("AGENTSPHERE_SANDBOX_URL", "https://gw.example.com")
    fake_patch = types.ModuleType("agentsphere_e2b_patch")
    monkeypatch.setitem(sys.modules, "agentsphere_e2b_patch", fake_patch)
    FakeSandbox.connect_kwargs = None

    class FakeTerminal:
        def __init__(self):
            self.keys = []

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def read_key(self, timeout=0.1):
            if self.keys:
                return self.keys.pop(0)
            import time

            time.sleep(0.05)
            return None

    fake_terminal = FakeTerminal()
    monkeypatch.setattr("agentsphere_cli.terminal.RawTerminal", lambda: fake_terminal)
    monkeypatch.setattr("agentsphere_cli.terminal.terminal_size", lambda: (80, 24))
    return fake_terminal


def _install(monkeypatch, chunks, events, stdin_keys=()):
    sink = []
    handle = FakeHandle(chunks, events, sink)
    pty = FakePty(handle, events, sink)
    FakeSandbox.current = FakeSandbox(pty)
    monkeypatch.setattr("e2b.Sandbox", FakeSandbox)
    return handle, pty


def test_login_requires_e2b_patch(tmp_path, monkeypatch, login_env):
    import sys

    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setitem(sys.modules, "agentsphere_e2b_patch", None)
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "login", "sbx-1"])
    assert result.exit_code == 2, all_output(result)
    assert "agentsphere-e2b-patch" in all_output(result)
    assert "401" in all_output(result)


def test_login_requires_sandbox_url(tmp_path, monkeypatch, login_env):
    monkeypatch.delenv("AGENTSPHERE_SANDBOX_URL")
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "login", "sbx-1"])
    assert result.exit_code == 2, all_output(result)
    assert "数据面访问地址" in all_output(result)


def test_login_passes_connection_options(tmp_path, monkeypatch, login_env):
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))
    events = {}
    handle, pty = _install(monkeypatch, [], events)
    runner = CliRunner()
    result = runner.invoke(
        cli,
        ["sandbox", "login", "sbx-1", "--user", "root", "--cwd", "/app"],
    )
    assert result.exit_code == 0, all_output(result)
    assert FakeSandbox.connect_kwargs == {
        "sandbox_id": "sbx-1",
        "api_key": "k",
        "api_url": "https://agentsandbox.example.com",
        "sandbox_url": "https://gw.example.com",
    }
    assert pty.create_kwargs["user"] == "root"
    assert pty.create_kwargs["cwd"] == "/app"
    assert pty.create_kwargs["timeout"] == 0
    assert pty.create_kwargs["size"].rows == 24
    assert pty.create_kwargs["size"].cols == 80
    assert handle.killed


def test_login_pumps_pty_output(tmp_path, monkeypatch, login_env):
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))
    events = {}
    handle, pty = _install(monkeypatch, [b"hello ", b"from pty"], events)
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "login", "sbx-1"])
    assert result.exit_code == 0, all_output(result)
    assert "hello from pty" in result.output
    assert handle.killed


def test_login_sends_keys_to_stdin(tmp_path, monkeypatch, login_env):
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))
    events = {}
    handle, pty = _install(monkeypatch, [b"$ "], events)
    login_env.keys = [b"e", b"c", b"h", b"o", b" hi\r"]
    runner = CliRunner()
    result = runner.invoke(cli, ["sandbox", "login", "sbx-1"])
    assert result.exit_code == 0, all_output(result)
    assert [data for _, data in pty.stdin] == [b"e", b"c", b"h", b"o", b" hi\r"]
    assert all(pid == handle.pid for pid, _ in pty.stdin)
