from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from types import SimpleNamespace

from ipchanger import doctor
from ipchanger.config import Config


class _Info:
    tor_version = "0.4.9.16"
    methods = ("COOKIE", "SAFECOOKIE")
    cookie_path = None


class _Controller:
    def __init__(self) -> None:
        self.closed = False

    @classmethod
    def from_config(cls, config: Config) -> "_Controller":
        return cls()

    def connect(self) -> _Info:
        return _Info()

    def get_version(self) -> str:
        return "0.4.9.16"

    def close(self) -> None:
        self.closed = True


class _FailedController(_Controller):
    def connect(self) -> _Info:
        raise doctor.TorControlError("cannot connect to the Tor control port")


class _Exit:
    ip = "185.220.101.5"
    source = "https://check.torproject.org/api/ip"
    is_tor = True


class DoctorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch.dict(
            os.environ,
            {
                "IPCHANGER_CONFIG_DIR": str(Path(self.temp.name) / "config"),
                "IPCHANGER_STATE_DIR": str(Path(self.temp.name) / "state"),
            },
            clear=False,
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def _checks(self, *, controller, binary, socks_ok, groups=None, systemd=(True, "not installed")):
        config = Config(rotation_mode="socks")
        with (
            patch.object(doctor, "TorController", controller),
            patch.object(doctor, "_tor_binary", return_value=binary),
            patch.object(doctor, "check_socks_port", return_value=socks_ok),
            patch.object(doctor, "_group_names", return_value=set(groups or ())),
            patch.object(doctor, "_systemd_service", return_value=systemd),
            patch.object(doctor, "running_pid", return_value=None),
            patch.object(doctor, "get_exit_ip", return_value=_Exit()),
        ):
            return doctor.run_checks(config)

    @staticmethod
    def _find(checks, name):
        return next(check for check in checks if check.name == name)

    def test_missing_binary_is_warn_when_control_port_works(self) -> None:
        checks = self._checks(controller=_Controller, binary=(None, None), socks_ok=True)
        self.assertEqual(self._find(checks, "Tor binary").status, "WARN")
        self.assertFalse(doctor.has_failures(checks))

    def test_missing_binary_fails_without_any_endpoint(self) -> None:
        checks = self._checks(controller=_FailedController, binary=(None, None), socks_ok=False)
        self.assertEqual(self._find(checks, "Tor binary").status, "FAIL")
        self.assertTrue(doctor.has_failures(checks))

    def test_tor_group_is_info_when_control_is_unusable(self) -> None:
        checks = self._checks(controller=_FailedController, binary=("/usr/bin/tor", "Tor 0.4.9.16"), socks_ok=True)
        self.assertEqual(self._find(checks, "Tor group").status, "INFO")

    def test_tor_group_warns_when_control_authenticated(self) -> None:
        checks = self._checks(controller=_Controller, binary=("/usr/bin/tor", "Tor 0.4.9.16"), socks_ok=True)
        self.assertEqual(self._find(checks, "Tor group").status, "WARN")

    def test_primary_group_counts_as_tor_group(self) -> None:
        group = SimpleNamespace(gr_name="debian-tor")
        with (
            patch.object(doctor.os, "getgroups", return_value=[]),
            patch.object(doctor.os, "getgid", return_value=4242),
            patch.object(doctor.os, "getegid", return_value=4242),
            patch.object(doctor.grp, "getgrgid", return_value=group),
        ):
            self.assertEqual(doctor._group_names(), {"debian-tor"})

    def test_uninstalled_systemd_unit_is_info(self) -> None:
        checks = self._checks(
            controller=_Controller,
            binary=("/usr/bin/tor", "Tor 0.4.9.16"),
            socks_ok=True,
            systemd=(True, "not installed"),
        )
        self.assertEqual(self._find(checks, "systemd service").status, "INFO")


if __name__ == "__main__":
    unittest.main()
