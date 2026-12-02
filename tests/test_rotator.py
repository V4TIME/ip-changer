from __future__ import annotations

import tempfile
import threading
import time
import unittest
from pathlib import Path
from typing import Any

from ipchanger.config import Config, ConfigError
from ipchanger.rotator import Rotator, RotationResult
from ipchanger.scheduler import Scheduler
from ipchanger.state import LogWriter, State, StateStore, read_log_records, tail_log_records
from ipchanger.torhttp import ExitIP, TorVerificationError


class FakeClock:
    def __init__(self) -> None:
        self.value = time.time()

    def __call__(self) -> float:
        self.value += 1.0
        return self.value


class FakeController:
    def __init__(self) -> None:
        self.signals = 0

    def __enter__(self) -> "FakeController":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:  # type: ignore[no-untyped-def]
        return None

    def signal_newnym(self) -> None:
        self.signals += 1


class FailingController(FakeController):
    def signal_newnym(self) -> None:
        raise RuntimeError("control port is down")


class UnreachableController(FakeController):
    def __enter__(self) -> "UnreachableController":
        raise RuntimeError("cannot connect to the Tor control port")


class RotatorTests(unittest.TestCase):
    def make_rotator(
        self,
        ips: list[str],
        controller: Any | None = None,
        state: State | None = None,
        identities: list[str] | None = None,
        should_stop: Any | None = None,
        **config_kwargs: Any,
    ) -> tuple[Rotator, StateStore, Path, list[float]]:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        store = StateStore(root / "state.json")
        store.save(state or State(last_ip="1.1.1.1", last_newnym=0))
        sleeps: list[float] = []
        values = list(ips)
        clock = FakeClock()

        def ip_getter(
            _config: Config,
            username: str | None = None,
            password: str | None = None,
        ) -> ExitIP:
            if identities is not None and username is not None:
                identities.append(username)
            value = values.pop(0) if values else (ips[-1] if ips else "1.1.1.1")
            return ExitIP(ip=value, is_tor=True, source="test")

        rotator = Rotator(
            Config(
                interval=10,
                change_timeout=5,
                poll_interval=0.25,
                **config_kwargs,
            ).validate(),
            state_store=store,
            log_writer=LogWriter(Config().validate(), root / "ipchanger.log"),
            controller_factory=lambda _config: controller or FakeController(),
            ip_getter=ip_getter,
            sleep=lambda seconds: sleeps.append(seconds),
            clock=clock,
            use_lock=False,
            should_stop=should_stop,
        )
        return rotator, store, root, sleeps

    def test_successful_rotation(self) -> None:
        rotator, store, root, _ = self.make_rotator(["2.2.2.2"])
        result = rotator.rotate()
        self.assertTrue(result.ok)
        self.assertTrue(result.changed)
        self.assertEqual(result.old_ip, "1.1.1.1")
        self.assertEqual(result.new_ip, "2.2.2.2")
        state = store.load()
        self.assertEqual(state.last_ip, "2.2.2.2")
        self.assertEqual(state.previous_ip, "1.1.1.1")
        self.assertEqual(state.total_rotations, 1)
        records = read_log_records(root / "ipchanger.log")
        self.assertEqual(records[-1]["event"], "rotation")
        self.assertTrue(records[-1]["ok"])

    def test_baseline_is_taken_when_state_is_empty(self) -> None:
        rotator, store, _, _ = self.make_rotator(
            ["1.1.1.1", "2.2.2.2"],
            state=State(last_ip=None),
        )
        result = rotator.rotate()
        self.assertTrue(result.ok)
        self.assertEqual(result.old_ip, "1.1.1.1")
        self.assertEqual(result.new_ip, "2.2.2.2")

    def test_same_exit_ip_is_reported_as_warning(self) -> None:
        rotator, store, _, _ = self.make_rotator(["1.1.1.1", "1.1.1.1", "1.1.1.1"])
        result = rotator.rotate()
        self.assertTrue(result.ok)
        self.assertFalse(result.changed)
        self.assertIn("reused", result.error or "")
        self.assertEqual(store.load().last_ip, "1.1.1.1")

    def test_control_failure_is_recorded(self) -> None:
        rotator, store, _, _ = self.make_rotator(["2.2.2.2"], controller=FailingController())
        result = rotator.rotate()
        self.assertFalse(result.ok)
        self.assertIn("control port", result.error or "")
        self.assertEqual(store.load().total_failures, 1)

    def test_rate_limit_sleeps(self) -> None:
        now = time.time()
        rotator, _, _, sleeps = self.make_rotator(
            ["2.2.2.2"],
            # A just-issued NEWNYM leaves the full 10 s quiet period, so this
            # cannot go non-positive if the machine stalls for a few seconds.
            state=State(last_ip="1.1.1.1", last_newnym=now),
        )
        rotator.rotate()
        self.assertEqual(len(sleeps), 1)
        self.assertGreater(sleeps[0], 0.0)

    def test_fetch_ip_updates_state(self) -> None:
        rotator, store, _, _ = self.make_rotator(["7.7.7.7"])
        result = rotator.fetch_ip()
        self.assertEqual(result.ip, "7.7.7.7")
        self.assertEqual(store.load().last_ip, "7.7.7.7")

    def test_verification_error_fails_rotation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = StateStore(root / "state.json")
            store.save(State(last_ip="1.1.1.1", last_newnym=0))

            def ip_getter(_config: Config) -> ExitIP:
                raise TorVerificationError("check service says this is not Tor")

            rotator = Rotator(
                Config(interval=10, change_timeout=5, poll_interval=0.25).validate(),
                state_store=store,
                log_writer=LogWriter(Config().validate(), root / "ipchanger.log"),
                controller_factory=lambda _config: FakeController(),
                ip_getter=ip_getter,
                sleep=lambda _seconds: None,
                clock=FakeClock(),
                use_lock=False,
            )
            result = rotator.rotate()
            self.assertFalse(result.ok)
            self.assertIsNone(result.new_ip)
            self.assertIn("not Tor", result.error or "")
            self.assertEqual(store.load().total_failures, 1)

    def test_control_mode_is_reported(self) -> None:
        controller = FakeController()
        rotator, _, root, _ = self.make_rotator(["2.2.2.2"], controller=controller)
        result = rotator.rotate()
        self.assertEqual(result.mode, "control")
        self.assertEqual(controller.signals, 1)
        self.assertEqual(result.as_dict()["mode"], "control")
        records = read_log_records(root / "ipchanger.log")
        self.assertEqual(records[-1]["mode"], "control")

    def test_socks_mode_uses_a_fresh_identity_and_no_controller(self) -> None:
        identities: list[str] = []
        rotator, _, root, _ = self.make_rotator(
            ["2.2.2.2"],
            controller=UnreachableController(),
            identities=identities,
            rotation_mode="socks",
        )
        result = rotator.rotate()
        self.assertTrue(result.ok)
        self.assertEqual(result.mode, "socks")
        self.assertEqual(len(identities), 1)
        self.assertTrue(identities[0].startswith("ipc-"))
        records = read_log_records(root / "ipchanger.log")
        self.assertEqual(records[-1]["mode"], "socks")

    def test_socks_mode_retries_with_a_fresh_identity(self) -> None:
        identities: list[str] = []
        rotator, _, _, _ = self.make_rotator(
            ["1.1.1.1", "1.1.1.1", "2.2.2.2"],
            identities=identities,
            rotation_mode="socks",
        )
        result = rotator.rotate()
        self.assertTrue(result.ok)
        self.assertTrue(result.changed)
        self.assertEqual(result.new_ip, "2.2.2.2")
        self.assertEqual(len(identities), 3)
        self.assertEqual(len(set(identities)), 3)

    def test_socks_mode_warns_when_identity_does_not_isolate(self) -> None:
        rotator, _, _, _ = self.make_rotator(["1.1.1.1"], rotation_mode="socks")
        result = rotator.rotate()
        self.assertTrue(result.ok)
        self.assertFalse(result.changed)
        self.assertIn("IsolateSOCKSAuth", result.error or "")

    def test_auto_mode_falls_back_to_socks(self) -> None:
        identities: list[str] = []
        rotator, _, _, _ = self.make_rotator(
            ["2.2.2.2"],
            controller=UnreachableController(),
            identities=identities,
            rotation_mode="auto",
        )
        result = rotator.rotate()
        self.assertTrue(result.ok)
        self.assertEqual(result.mode, "socks")
        self.assertEqual(len(identities), 1)

    def test_auto_mode_prefers_the_control_port(self) -> None:
        controller = FakeController()
        rotator, _, _, _ = self.make_rotator(
            ["2.2.2.2"], controller=controller, rotation_mode="auto"
        )
        result = rotator.rotate()
        self.assertEqual(result.mode, "control")
        self.assertEqual(controller.signals, 1)

    def test_rotation_is_cancelled_before_it_starts_when_stopping(self) -> None:
        rotator, store, _, sleeps = self.make_rotator(
            ["2.2.2.2"], rotation_mode="socks", should_stop=lambda: True
        )
        result = rotator.rotate()
        self.assertFalse(result.ok)
        self.assertIn("cancelled", result.error or "")
        self.assertEqual(sleeps, [])
        self.assertEqual(store.load().last_ip, "1.1.1.1")
        self.assertEqual(store.load().total_failures, 0)

    def test_socks_polling_aborts_when_the_daemon_stops(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = StateStore(root / "state.json")
            store.save(State(last_ip="1.1.1.1"))
            calls: list[int] = []
            flag = {"stop": False}

            def ip_getter(config: Config, **_kwargs: Any) -> ExitIP:
                calls.append(1)
                flag["stop"] = True
                raise OSError("proxy offline")

            config = Config(
                interval=10,
                change_timeout=30,
                poll_interval=2.0,
                rotation_mode="socks",
            ).validate()
            rotator = Rotator(
                config,
                state_store=store,
                log_writer=LogWriter(config, root / "ipchanger.log"),
                ip_getter=ip_getter,
                sleep=lambda seconds: None,
                clock=time.time,
                use_lock=False,
                should_stop=lambda: flag["stop"],
            )
            started = time.monotonic()
            result = rotator.rotate()
            self.assertFalse(result.ok)
            self.assertIn("cancelled", result.error or "")
            self.assertEqual(len(calls), 1)
            self.assertLess(time.monotonic() - started, 2.0)


class FakeRotator:
    def __init__(self, ok: bool = True) -> None:
        self.calls = 0
        self.ok = ok

    def rotate(self) -> RotationResult:
        self.calls += 1
        return RotationResult(
            ok=self.ok,
            changed=True,
            old_ip="1.1.1.1",
            new_ip="2.2.2.2" if self.ok else None,
            is_tor=True,
            source="test",
            error=None if self.ok else "failed",
            duration_ms=1,
        )


class LogWriterTests(unittest.TestCase):
    def test_disabled_logging_writes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ipchanger.log"
            writer = LogWriter(Config(log_enabled=False).validate(), path)
            record = writer.append("rotation", ok=True)
            self.assertEqual(record["event"], "rotation")
            self.assertFalse(path.exists())

    def test_tail_reads_recent_records(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ipchanger.log"
            writer = LogWriter(Config().validate(), path)
            for index in range(5):
                writer.append("rotation", ok=True, index=index)
            recent = tail_log_records(2, path)
            self.assertEqual([item["index"] for item in recent], [3, 4])


class SchedulerTests(unittest.TestCase):
    def test_once_calls_rotator(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "state.json")
            fake = FakeRotator()
            scheduler = Scheduler(
                Config().validate(),
                fake,  # type: ignore[arg-type]
                state_store=store,
                sleep=lambda _seconds: None,
            )
            code = scheduler.run(interval=10, once=True)
            self.assertEqual(code, 0)
            self.assertEqual(fake.calls, 1)

    def test_once_logs_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            messages: list[str] = []
            scheduler = Scheduler(
                Config().validate(),
                FakeRotator(ok=False),  # type: ignore[arg-type]
                state_store=StateStore(Path(tmp) / "state.json"),
                sleep=lambda _seconds: None,
                log=messages.append,
            )
            code = scheduler.run(interval=10, once=True)
            self.assertEqual(code, 1)
            self.assertTrue(any("rotation failed" in message for message in messages))

    def test_each_run_starts_a_new_session(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = StateStore(Path(tmp) / "state.json")
            store.save(State(started_at=1.0, next_rotation=2.0))
            scheduler = Scheduler(
                Config().validate(),
                FakeRotator(),  # type: ignore[arg-type]
                state_store=store,
                sleep=lambda _seconds: None,
                wall_clock=lambda: 999.0,
            )
            code = scheduler.run(interval=10, once=True)
            self.assertEqual(code, 0)
            state = store.load()
            self.assertEqual(state.started_at, 999.0)
            self.assertIsNone(state.next_rotation)

    def test_interval_below_minimum_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            scheduler = Scheduler(
                Config().validate(),
                FakeRotator(),  # type: ignore[arg-type]
                state_store=StateStore(Path(tmp) / "state.json"),
            )
            with self.assertRaises(ConfigError):
                scheduler.run(interval=5, once=True)

    def test_stop_before_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = FakeRotator()
            event = threading.Event()
            event.set()
            scheduler = Scheduler(
                Config().validate(),
                fake,  # type: ignore[arg-type]
                state_store=StateStore(Path(tmp) / "state.json"),
                stop_event=event,
            )
            code = scheduler.run(interval=10, immediate=False)
            self.assertEqual(code, 0)
            self.assertEqual(fake.calls, 0)


if __name__ == "__main__":
    unittest.main()
