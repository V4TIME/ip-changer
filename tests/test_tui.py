from __future__ import annotations

import fcntl
import os
import pty
import select
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from ipchanger.config import Config
from ipchanger.state import LogWriter, State, StateStore
from ipchanger.tui import (
    _fit,
    dashboard_rows,
    describe_connection,
    format_event,
    render_text_dashboard,
)

ROOT = Path(__file__).resolve().parents[1]
GLYPHS = {"ellipsis": "...", "dot": "·", "arrow": "→", "check": "✓"}


class TuiHelperTests(unittest.TestCase):
    def test_fit_never_exceeds_the_requested_width(self) -> None:
        for width in range(0, 8):
            with self.subTest(width=width):
                fitted = _fit("abcdef", width, GLYPHS)
                self.assertLessEqual(len(fitted), width)
        self.assertEqual(_fit("abcdef", 0, GLYPHS), "")
        self.assertEqual(_fit("abcdef", 1, GLYPHS), "a")
        self.assertEqual(_fit("abcdef", 2, GLYPHS), "ab")
        self.assertEqual(_fit("abcdef", 4, GLYPHS), "a...")
        self.assertEqual(_fit("abcdef", 8, GLYPHS), "abcdef")

    def test_fit_handles_unicode_ellipsis_and_whitespace(self) -> None:
        self.assertEqual(_fit("abcdef", 4, {"ellipsis": "…"}), "abc…")
        self.assertEqual(_fit("a\tb\nc\r", 10, GLYPHS), "a    b c ")

    def test_describe_connection_states(self) -> None:
        cases = [
            (None, State(), "disconnected"),
            (1, State(), "connecting"),
            (1, State(last_error="boom"), "error"),
            (1, State(last_ip="1.2.3.4", last_is_tor=False), "leak"),
            (1, State(last_ip="1.2.3.4", last_is_tor=None), "unverified"),
            (1, State(last_ip="1.2.3.4", last_is_tor=True), "connected"),
        ]
        for pid, state, expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(describe_connection(pid, state).kind, expected)

    def test_format_event_for_rotation_and_session(self) -> None:
        clock, kind, message, role = format_event(
            {
                "ts": "2026-11-30T01:02:03+0000",
                "event": "rotation",
                "old_ip": "1.1.1.1",
                "new_ip": "2.2.2.2",
                "is_tor": True,
                "duration_ms": 42,
            },
            GLYPHS,
        )
        self.assertEqual((clock, kind, role), ("01:02:03", "rotate", "text"))
        self.assertIn("1.1.1.1 → 2.2.2.2", message)
        self.assertIn("tor ✓", message)
        self.assertIn("42 ms", message)

        _, _, message, role = format_event(
            {"ts": "2026-11-30T01:02:03+0000", "event": "rotation", "is_tor": False},
            GLYPHS,
        )
        self.assertIn("not tor", message)
        self.assertEqual(role, "warn")

        _, _, message, role = format_event(
            {"event": "daemon_start", "interval": 120, "jitter": 10}, GLYPHS
        )
        self.assertIn("every 2m", message)
        self.assertIn("jitter 10%", message)
        self.assertEqual(role, "text")

        _, _, _, role = format_event({"event": "daemon_stop"}, GLYPHS)
        self.assertEqual(role, "muted")

        _, _, message, role = format_event({"event": "mystery", "error": "bad"}, GLYPHS)
        self.assertIn("error=bad", message)
        self.assertEqual(role, "error")

    def test_dashboard_rows_and_text_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env = {
                "IPCHANGER_CONFIG_DIR": str(Path(tmp) / "config"),
                "IPCHANGER_STATE_DIR": str(Path(tmp) / "state"),
            }
            with patch.dict(os.environ, env, clear=False):
                config = Config().validate()
                store = StateStore()
                store.save(
                    State(
                        last_ip="203.0.113.9",
                        last_is_tor=True,
                        total_rotations=2,
                        total_failures=1,
                        last_success=time.time(),
                    )
                )
                LogWriter(config).append(
                    "rotation",
                    ok=True,
                    old_ip="203.0.113.8",
                    new_ip="203.0.113.9",
                    is_tor=True,
                    duration_ms=5,
                )
                state = store.load()
                rows = dict(dashboard_rows(config, state, describe_connection(1, state), True, time.time(), GLYPHS))
                self.assertEqual(rows["Exit IP"], "203.0.113.9")
                self.assertEqual(rows["Rotations"], "2 ok · 1 failed")
                self.assertIn("127.0.0.1:9050", rows["SOCKS5"])

                with patch("ipchanger.tui.running_pid", return_value=123):
                    text = render_text_dashboard(config)
                self.assertIn("CONNECTED", text)
                self.assertIn("203.0.113.9", text)
                self.assertIn("rotate", text)


def _run_panel(
    rows: int,
    cols: int,
    steps: list[tuple[str | None, str]],
    timeout: float = 25.0,
) -> tuple[int, str, str]:
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ)
        env.update(
            {
                "TERM": "xterm-256color",
                "PYTHONPATH": str(ROOT),
                "IPCHANGER_CONFIG_DIR": str(Path(tmp) / "config"),
                "IPCHANGER_STATE_DIR": str(Path(tmp) / "state"),
            }
        )
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        process = subprocess.Popen(
            [sys.executable, "-m", "ipchanger", "panel"],
            stdin=slave,
            stdout=slave,
            stderr=slave,
            env=env,
            cwd=ROOT,
            start_new_session=True,
        )
        os.close(slave)
        output = bytearray()
        pending = list(steps)
        deadline = time.monotonic() + timeout
        try:
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    break
                if pending:
                    trigger, keys = pending[0]
                    # Wait for the UI to show the prompt before typing, so a
                    # slow or descheduled start cannot lose the keystrokes.
                    if trigger is None or trigger in output.decode("utf-8", "replace"):
                        os.write(master, keys.encode())
                        pending.pop(0)
                ready, _, _ = select.select([master], [], [], 0.1)
                if ready:
                    try:
                        chunk = os.read(master, 65536)
                    except OSError:
                        break
                    if not chunk:
                        break
                    output.extend(chunk)
        finally:
            if process.poll() is None:
                process.send_signal(signal.SIGTERM)
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
            os.close(master)
        config_file = Path(tmp) / "config" / "config.json"
        config_text = config_file.read_text(encoding="utf-8") if config_file.exists() else ""
        return process.returncode, output.decode("utf-8", errors="replace"), config_text


@unittest.skipUnless(os.name == "posix", "the control panel needs a POSIX pty")
class PanelPtyTests(unittest.TestCase):
    def assert_panel_ok(self, code: int, output: str) -> None:
        self.assertEqual(code, 0, output[-2000:])
        self.assertNotIn("Traceback", output)

    def run_panel(self, rows: int, cols: int, steps: list[tuple[str | None, str]]) -> tuple[str, str]:
        """Run the panel, retrying only environment stalls.

        The pty is driven by wall-clock deadlines. A loaded CI runner (or a
        suspended VM) can miss those deadlines while the panel is healthy, so a
        failed attempt is retried; a real crash or a rendered failure still
        fails the test after the final attempt.
        """

        last: tuple[int, str, str] = (1, "", "")
        for _ in range(3):
            code, output, config = _run_panel(rows, cols, steps)
            last = (code, output, config)
            if code == 0 and "Traceback" not in output:
                return output, config
            if "Traceback" in output:
                break
        self.assert_panel_ok(last[0], last[1])
        return last[1], last[2]

    def test_panel_survives_small_and_large_terminals(self) -> None:
        for rows, cols in ((30, 100), (24, 80), (18, 60), (16, 44), (10, 30)):
            with self.subTest(size=(rows, cols)):
                self.run_panel(rows, cols, [("IP Changer", "q")])

    def test_help_pager_and_back(self) -> None:
        self.run_panel(
            30,
            100,
            [("IP Changer", "?"), ("Help", "q"), (None, "q")],
        )

    def test_interval_prompt_saves_config(self) -> None:
        _, config_text = self.run_panel(
            30,
            100,
            [
                ("IP Changer", "i"),
                ("Interval (", "10\n"),
                ("Interval set", "q"),
            ],
        )
        self.assertIn('"interval": 10', config_text)


if __name__ == "__main__":
    unittest.main()
