import shutil
import sys

_KEY_MAP = {
    "H": b"\x1b[A",
    "P": b"\x1b[B",
    "K": b"\x1b[D",
    "M": b"\x1b[C",
    "G": b"\x1b[H",
    "O": b"\x1b[F",
    "R": b"\x1b[2~",
    "S": b"\x1b[3~",
    "I": b"\x1b[5~",
    "Q": b"\x1b[6~",
}


def terminal_size() -> tuple[int, int]:
    size = shutil.get_terminal_size()
    return size.columns, size.lines


class RawTerminal:
    def __init__(self):
        self._posix_mode = None
        self._msvcrt = None

    def __enter__(self):
        if sys.platform == "win32":
            import msvcrt

            self._msvcrt = msvcrt
        else:
            import termios

            self._posix_mode = termios.tcgetattr(sys.stdin.fileno())
            tty = getattr(termios, "tty", None)
            import tty as tty_mod

            tty_mod.setraw(sys.stdin.fileno())
        return self

    def __exit__(self, exc_type, exc, tb):
        if self._posix_mode is not None:
            import termios

            termios.tcsetattr(
                sys.stdin.fileno(), termios.TCSADRAIN, self._posix_mode
            )
        return False

    def read_key(self, timeout: float = 0.1) -> bytes | None:
        if self._msvcrt is not None:
            import time

            deadline = time.monotonic() + timeout
            while True:
                if self._msvcrt.kbhit():
                    ch = self._msvcrt.getwch()
                    if ch in ("\x00", "\xe0"):
                        special = self._msvcrt.getwch()
                        return _KEY_MAP.get(special)
                    return ch.encode("utf-8")
                now = time.monotonic()
                if now >= deadline:
                    return None
                time.sleep(min(0.01, deadline - now))
        import select

        rlist, _, _ = select.select([sys.stdin], [], [], timeout)
        if not rlist:
            return None
        data = sys.stdin.buffer.read1(65536)
        return data or None
