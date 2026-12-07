# Changelog

## Unreleased

- Malformed input now fails safely:
  - a `check_urls` entry with an out-of-range or invalid port is rejected by
    `config set`, and a malformed URL, redirect or over-long IDNA host that
    reaches `http_get` becomes a clear check error instead of an uncaught
    `ValueError`/`UnicodeEncodeError`;
  - HTTP responses shorter than their `Content-Length`, and bodies that time
    out mid-read, are rejected instead of being parsed as a truncated IP;
  - non-UTF-8 or wrong-typed config/state files are rejected or reset instead
    of crashing the CLI;
  - all boolean config values are type-checked;
  - HTTP check responses are capped at 1 MiB, including chunked bodies,
    decompression and chunk framing;
  - negative `Content-Length` values are rejected.
- `ipchanger config reset` now recovers a corrupt or invalid config file
  instead of requiring it to be deleted by hand.
- `ipchanger stop` re-checks the daemon's command line before sending
  `SIGKILL`, so a recycled PID cannot kill an unrelated process.
- Permissions are tightened only where the app owns the path: a custom
  `--config` under a shared parent such as `/tmp` no longer chmods that parent,
  and new logs are created `0600` from the first byte.
- Stale or corrupt PID files are removed by `status`/`start`, and `get.sh`
  reports a failed download with a clear message and exit code `1`.
- Wrong-typed configuration values now fail with a clear `ConfigError` instead
  of crashing, and `start`/`restart` persist `--interval`/`--jitter` overrides.
- Scheduler sessions reset their uptime on start, and `doctor` counts the
  primary group when checking access to the Tor cookie.
- The panel never renders past the requested width, tolerates terminals that
  cannot hide the cursor, and its pty tests no longer race curses startup.
- `SIGTERM`/`SIGINT` now interrupts a rotation retry loop, so `ipchanger stop`
  shuts down cleanly within its timeout instead of falling back to `SIGKILL`.

## 1.3.2 - 2026-11-29

- Setup is easier and fails earlier:
  - `install.sh --mode {auto,control,socks}` picks the rotation strategy.
  - `install.sh --skip-packages` uses Tor/Python that are already installed.
  - Interval and mode are validated before packages, files or torrc change.
  - Orbot users can install without a local Tor daemon:
    `./install.sh --skip-packages --mode socks --no-service`.
  - Termux installs `termux-services` separately, so a missing optional package
    no longer aborts the whole install.
  - macOS creates the torrc when Homebrew has not, and the installer refuses to
    run Homebrew as root.
  - The wrapper and helper scripts use the detected Python interpreter
    (`python3` or `python`), not a hardcoded `python3`.
  - Copied `__pycache__` directories are removed and the PATH hint shows the
    exact `export` line.
- `uninstall.sh` now removes system installs with the right privileges, finds
  per-user installs when run as root, and falls back to the installed copy of
  `configure_tor.py` if the clone is gone.
- `get.sh` invokes `install.sh` through `bash`, so a tarball that lost the
  executable bit still installs.
- `doctor` no longer reports `FAIL` for a missing `tor` binary when a working
  control or SOCKS endpoint exists; it reports `WARN` and explains that the
  binary is only needed to start Tor locally. The Tor-group warning is only
  shown when the control port is actually in use, and an uninstalled systemd
  unit is `INFO`, not `WARN`.
- `status --json` now includes `rotation_mode`.
- SOCKS rotation offers only username/password when credentials are supplied,
  so a proxy cannot silently choose no-auth and drop the circuit isolation.
  String booleans such as `"IsTor": "false"` are parsed correctly.
- The systemd unit treats its state directories as optional, so a first start
  cannot fail because `~/.local/state/ipchanger` does not exist yet.

## 1.3.1 - 2026-11-26

- Removed the Android note app (`noteapp/`), its Kivy/Buildozer configuration,
  the `apk` workflow and the APK diagnostics script. This repository is the
  terminal/Termux IP Changer; it does not ship a VPN or an Android app.
- CI no longer runs note-app storage tests.

## 1.3.0 - 2026-11-25

- Added SOCKS-identity rotation (`rotation_mode=socks`): every attempt uses a
  fresh SOCKS5 username/password, so Tor builds a new circuit even when the
  control port is unreachable. This is the mode that works with **Orbot**,
  which never exposes its control socket to other apps.
- Added `rotation_mode` (`auto`, `control`, `socks`) with validation; `auto`
  probes the control port and falls back to SOCKS.
- Added `ipchanger rotate --mode {auto,control,socks}` and `mode` in JSON
  output, log records and `status`.
- `doctor` now reports the rotation mode, downgrades an unreachable control
  port to a warning when SOCKS is allowed, and explains the Orbot case.
- The panel's Proxy row shows the rotation mode; its footer explains that SOCKS
  rotation does not redirect other apps by itself.
- Verified against a real Tor 0.4.9.16 with the control port closed: two
  rotations produced distinct, confirmed Tor exit IPs in `socks` mode.

## 1.2.0 - 2026-11-24

- Rebuilt the control panel: one filled connection bar (connected, connecting,
  unverified, not-using-Tor, disconnected), a two-column status grid, a live
  bottom-anchored activity tail, and a 1 Hz redraw gate instead of a busy loop.
- Restored every panel control after a regression that removed them: interval,
  jitter, logging, verification, log pager, doctor, config and help.
- Fixed `ipchanger.tui` failing to import, which broke `ipchanger` and
  `ipchanger panel` entirely.
- Added `ipchanger/theme.py` with the palette, glyphs and layout metrics, plus a
  monochrome and ASCII fallback for terminals without colour or UTF-8.
- Added `noteapp/`, an offline Android note app (Kivy) with private atomic
  storage, corruption recovery, legacy import, and its own tests.
- Added `.github/workflows/apk.yml` to build the note APK in CI, verified by a
  green run producing `pixnote-debug-apk` (41.8 MB).
- Added `docs/AUDIT.md` with findings, verification and remaining risks.

## 1.1.1 - 2026-11-11

- One-command installation for Linux, macOS and Termux, with a supported
  platform table and a “Why choose IP Changer?” comparison.
- Added `docs/BROWSER_SETUP.md` with desktop Chrome/Chromium/Edge/Brave,
  Firefox, Android/Orbot, `torsocks` and `proxychains` instructions.
- Fixed the installer's torrc step to use sudo when run as a non-root user
  (also makes the documented macOS no-sudo install work).

## 1.1.0 - 2026-11-11

- Added a logging switch: `ipchanger logs --on/--off/--status` and panel key `g`.
  Existing logs are preserved; disabling only stops new writes.
- Added panel key `t` to toggle exit-IP verification, and an `Options` row that
  shows both settings at a glance.
- The panel now shows the latest rotation event and displays the interval in
  seconds alongside the human-readable value.
- Added a complete step-by-step tutorial in `docs/TUTORIAL.md`.

## 1.0.1 - 2026-11-11

- Added `get.sh`, a one-command bootstrap that downloads the repository and runs
  the installer with any `install.sh` arguments. It accepts branches, tags and
  commit hashes via `IPCHANGER_REF`.
- Documented the full installation sequence and compared it step by step with
  the upstream `techchipnet/ip-changer` installer.

## 1.0.0 - 2026-11-10

Initial release.

- Tor control protocol implementation with cookie, password and null auth.
- SOCKS5 + HTTPS exit-IP verification without third-party packages.
- Real scheduler with validated interval and optional jitter.
- Curses control panel with live countdown, rotate-now, interval/jitter editing,
  log viewer and diagnostics.
- Detached daemon with start/stop/restart/status and PID/lock handling.
- Atomic JSON state and rotated JSONL logs.
- `ipchanger doctor` diagnostics.
- Installer/uninstaller for Debian-family, Arch, Fedora, openSUSE, Alpine,
  macOS (CLI) and Termux.
- torrc backup, managed block, validation and correct Tor group discovery.
- Upstream `techchipnet/ip-changer` review with line-referenced bugs.
