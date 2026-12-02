from __future__ import annotations

import json
import stat
import tempfile
import unittest
from pathlib import Path

from ipchanger.config import Config, ensure_private_dir
from ipchanger.state import LogWriter, State, StateStore, running_pid


class StateCorruptionTests(unittest.TestCase):
    def test_non_utf8_state_falls_back_to_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            path.write_bytes(b"\xff\xfe\x00not utf-8")
            state = StateStore(path).load()
            self.assertEqual(state, State())

    def test_wrong_typed_fields_are_dropped(self) -> None:
        raw = {
            "last_ip": 123,
            "previous_ip": ["203.0.113.1"],
            "last_is_tor": "yes",
            "last_attempt": "soon",
            "total_rotations": "many",
            "total_failures": True,
            "pid": "42",
            "last_source": 7,
        }
        state = State.from_dict(raw)
        self.assertEqual(state, State())

    def test_valid_fields_survive_a_mixed_record(self) -> None:
        state = State.from_dict(
            {
                "last_ip": "203.0.113.9",
                "last_is_tor": True,
                "total_rotations": 3,
                "started_at": 1.5,
                "pid": 42,
                "total_failures": "bad",
            }
        )
        self.assertEqual(state.last_ip, "203.0.113.9")
        self.assertTrue(state.last_is_tor)
        self.assertEqual(state.total_rotations, 3)
        self.assertEqual(state.started_at, 1.5)
        self.assertEqual(state.pid, 42)
        self.assertEqual(state.total_failures, 0)

    def test_non_object_state_falls_back(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            path.write_text(json.dumps([1, 2, 3]), encoding="utf-8")
            self.assertEqual(StateStore(path).load(), State())


class PrivateDirTests(unittest.TestCase):
    def test_new_directory_becomes_private(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "new" / "nested"
            ensure_private_dir(path)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o700)

    def test_existing_directory_mode_is_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "shared"
            path.mkdir()
            path.chmod(0o755)
            ensure_private_dir(path)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o755)

    def test_a_file_in_place_of_a_directory_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "file"
            path.write_text("x", encoding="utf-8")
            with self.assertRaises(NotADirectoryError):
                ensure_private_dir(path)


class LogPermissionTests(unittest.TestCase):
    def test_new_log_is_private_from_creation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "logs" / "ipchanger.log"
            LogWriter(Config(), path).append("test")
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)


class PidFileTests(unittest.TestCase):
    def test_corrupt_pid_file_is_removed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ipchanger.pid"
            path.write_text("not-a-pid", encoding="utf-8")
            self.assertIsNone(running_pid(path))
            self.assertFalse(path.exists())

    def test_dead_pid_file_is_removed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ipchanger.pid"
            path.write_text("999999", encoding="utf-8")
            self.assertIsNone(running_pid(path))
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
