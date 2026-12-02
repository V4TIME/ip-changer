# Audit — 2026-11-29

Scope: the terminal control panel and CLI (`ipchanger/`). Severity is about
user impact, not code style.

## Findings and fixes

| # | Severity | Finding | Fix |
| --- | --- | --- | --- |
| 1 | **Critical** | `ipchanger/tui.py` did not import: `ImportError: cannot import name 'Visual' from 'ipchanger.theme'`. Every `ipchanger` / `ipchanger panel` invocation crashed on start. | `Visual` and `_build_visual` now live in `tui.py`; `theme.py` exports tokens only. |
| 2 | **Critical** | The "blocky" rewrite had deleted the panel's actual controls (interval, jitter, logging, verification, log pager, doctor, config, help, non-TTY fallback). | Restored all controls; the blocky status bar is now an addition, not a replacement. |
| 3 | **High** | Rotation only worked through `SIGNAL NEWNYM`. Orbot never exposes its control port to other apps, so rotation could not work on Android. | Added `rotation_mode=socks`: a fresh SOCKS5 username/password per attempt, which Tor isolates into a new circuit. `auto` probes control and falls back. Verified live against real Tor with the control port closed. |
| 4 | **Medium** | `doctor` reported an unreachable control port as `FAIL` even when SOCKS rotation was configured, implying the tool was broken when it was not. | Control-port failure is now `WARN` when the mode allows SOCKS, with the Orbot explanation; the mode itself is an explicit row. |
| 5 | **Medium** | The SOCKS client offered no-auth and username/password together. A proxy that chose no-auth would silently drop the credentials, so Tor would not isolate the circuit and rotation could quietly stop changing the exit. | When credentials are supplied, only username/password is offered; a no-auth reply is rejected instead of being accepted. Added regression tests with an auth-only proxy. |
| 6 | **Medium** | `doctor` reported `FAIL` when the `tor` binary was absent even though a working control or SOCKS endpoint existed. That is normal for Orbot and for a Tor daemon installed elsewhere. | Missing binary is `WARN` when an endpoint works, with an explanation; it stays `FAIL` only when no endpoint works. |
| 7 | **Medium** | The systemd unit named `ReadWritePaths` that may not exist before the first run. systemd can refuse to start the unit when such a path is missing. | Both paths are optional (`-` prefix); the daemon creates them itself. |
| 8 | **Low** | `status --json` did not expose `rotation_mode`, so scripts could not tell control from SOCKS rotation. | Added `rotation_mode` to the payload and a CLI test. |
| 9 | **Low** | The installer required a local `tor` binary even for the Orbot path, where only a SOCKS proxy exists. | `--mode socks --skip-packages` now skips torrc setup and local Tor start, warns, and waits for the SOCKS port instead. |
| 10 | **Low** | Installer and helper scripts hardcoded `python3`; some Termux and minimal systems only provide `python`. | Use the detected interpreter (`python3`, then `python`) for the wrapper, `configure_tor.py` and the port wait. |
| 11 | **Low** | Uninstall chose per-user paths even when a system install existed, and `get.sh` required the tarball's executable bit. | Uninstall now detects system vs per-user installs and uses sudo when needed; `get.sh` runs `install.sh` through `bash`. |
| 12 | **Low** | `"IsTor": "false"` (a string) was treated as truthy. | String booleans are parsed explicitly; added a regression test. |
| 13 | **Medium** | A SIGTERM/SIGINT arriving during a rotation retry kept the daemon busy until every SOCKS attempt finished (~14s with the default retries, up to `change_timeout`). `ipchanger stop` then fell back to SIGKILL after 10s instead of shutting down cleanly. | The daemon shares its stop event with the rotator; retry and verification waits now wake on shutdown and return a cancelled result. Two regression tests cover the pre-start and in-flight cases. |

## Verification performed

| Check | Result |
| --- | --- |
| `python -m unittest discover -s tests` | 88 passed (32 subtests) |
| `python -m pytest -q --cov=ipchanger` | 88 passed, 60% overall; TUI logic exercised by unit + pty tests |
| `python -m compileall ipchanger scripts tests` | clean |
| Panel under a pty at 100×30, 80×24, 60×18, 44×16, 30×10 | automated in `tests/test_tui.py`: exit 0, no traceback |
| Non-TTY `ipchanger panel` | plain-text dashboard, exit 0 |
| `tests` workflow on GitHub Actions | 3.10 / 3.11 / 3.12 / 3.13 / 3.14 |
| `install.sh --dry-run` with `--interval`, `--mode`, `--skip-packages` | correct plan, exit 0 |
| `install.sh --dry-run` with interval `5` or mode `vpn` | exits 1 before changing anything |
| `get.sh --dry-run` from a local tarball | downloads, extracts, runs the installer |
| `uninstall.sh --dry-run --purge` | targets the per-user paths, exit 0 |
| Live Tor 0.4.9.16, `rotation_mode=control` | two rotations changed the exit IP: `203.55.81.1 → 192.42.116.56 → 192.42.116.143` |
| Live Tor 0.4.9.16, `rotation_mode=socks`, control port deliberately closed | two rotations changed the exit IP: `192.42.116.143 → 23.191.200.81 → 203.55.81.2`, `mode: "socks"` |
| Live Tor 0.4.9.16, `rotation_mode=socks` after auth-only negotiation | `192.42.116.95 → 185.220.101.104`, `mode: "socks"` |
| Live Tor 0.4.9.16, `rotation_mode=auto` | fell back to `socks` with the control port closed, then used `control` after it was restored |
| `doctor` with SOCKS mode and a closed control port | control port `WARN` with the Orbot explanation; SOCKS and exit IP `OK` |
| `doctor` with no `tor` binary but a working endpoint | binary `WARN`, exit 0 |

### Regression pass — 2026-12-01

Re-ran the full suite and the CLI/panel smoke tests after fixing six issues found
in this pass: config values with the wrong type now raise `ConfigError` instead of
crashing; session uptime resets when the daemon or scheduler starts; the primary
group counts as `debian-tor`; `_fit()` never returns more than the requested
width; `curs_set(0)` failures are ignored; and `start`/`restart` persist
`--interval`/`--jitter` overrides. No live Tor daemon was available in this
environment, so the live rotation rows above were not repeated; mocked
control/SOCKS tests and the expected-failure paths were exercised.

### Second sandbox pass — 2026-12-01

A disposable Termux-style install (`PREFIX`/`HOME` in an isolated temporary
directory) was driven by a 161-check harness with a live-ticking checklist.
Every check passed:

| Area | Checks |
| --- | --- |
| CLI basics, status, config, duration parsing | 45 |
| Daemon lifecycle, logs, expected no-Tor failures | 31 |
| Fake SOCKS5/control server success paths (SOCKS, control, auto, auth, fallback, require_tor) | 17 |
| Interactive panel under a pty (sizes, prompts, pagers, toggles, resize, locales, connected state) | 27 |
| Installer, uninstaller, `get.sh`, `configure_tor.py` | 23 |
| Static quality (bash/compile/imports/pyproject/systemd/wrapper/repo unit suite) | 8 |
| Corrupt state/config/pid/log and permission/secret edges | 10 |

The pass found one additional bug: shutdown was not honoured inside the rotation
retry loop (row 13). After the fix, SIGTERM is observed within the stop timeout
and the daemon removes its pid/state cleanly. The sandbox, harness, logs and
downloaded material were deleted after the run; no files were installed into the
real home.

### Not verified here

- **Orbot itself was not available here.** SOCKS rotation was proven against a
  local Tor 0.4.9.16 with its control port closed. Orbot exposes the same Tor
  SOCKS listener, but the end-to-end phone test is still owed.
- **No Android app is shipped.** This repository is the terminal/Termux tool.
  It is not a VPN and does not route other apps' traffic.

## Design system

`ipchanger/theme.py` is the source of truth; the table below mirrors it.

| Role | Hex | xterm-256 | Contrast on `#000000` |
| --- | --- | --- | --- |
| Text | `#d0d0d0` | 252 | 13.6:1 |
| Muted | `#8a8a8a` | 245 | 6.1:1 |
| Rule | `#585858` | 240 | 3.0:1 |
| Accent | `#83a598` | 109 | 7.8:1 |
| OK | `#87a987` | 108 | 8.1:1 |
| Warn | `#d7a263` | 179 | 9.2:1 |
| Error | `#c46a6a` | 174 | 5.6:1 |

The panel paints no background of its own: it calls `curses.use_default_colors()`
and draws on the terminal's background (falling back to black when that fails).
Contrast is therefore a property of the user's terminal; the ratios above are
against black. On 8-colour terminals the roles map to white/cyan/green/yellow/
red. Rule and muted are deliberately low-emphasis; body text clears WCAG AA
(4.5:1) on a dark background.

Rules applied:

- One accent, used only for the primary action.
- State is carried by word + shape, never by colour alone.
- Square corners, 1 px hairlines, no shadows, gradients or glow.
- Terminal panel: filled status bar, 14-column label grid, two columns at
  ≥ 88 cells, one below, bottom-anchored live log, 200 ms input poll with a
  1 Hz redraw gate.

Rejected as slop: purple/indigo gradients, neon on black, glass effects,
three-card feature grids, dim-only secondary text, ASCII box art.

## Remaining risks

1. **Tor mode is not a VPN.** It rotates the exit node; apps only benefit when
   they send traffic to the SOCKS proxy. The panel says this on screen.
2. **SOCKS rotation is per-identity, not global.** A fresh username/password
   gets a fresh circuit, but a client that keeps using one credential pair
   keeps one exit. Orbot in VPN mode routes apps itself, so its own
   new-identity control is what moves that traffic. The tool proves SOCKS-only
   rotation works; it cannot reconfigure other apps.
3. **No exit selection.** Tor chooses the exit; there is no country picker, by
   design of the network.
4. **The palette assumes a dark terminal.** The panel uses the terminal's default
   background, and the muted colours lose contrast on a light theme. There is no
   light-mode palette yet.
