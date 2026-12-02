# FreeLLMAPI todo list

Generated: 2026-11-30 01:06

## Request (verbatim)

> hey check tor exit ip changer terminal version check every corner try some tests every keypoint also make sure to use every skill make a todo list to check and read check maximum tests and fix if any bugs

This todo list outlines the development of a robust, terminal-based Tor IP rotation utility. The focus is on reliability, verification, and "bulletproof" error handling as requested.

### Phase 1: Environment & Foundation
1.  [ ] **Define System Requirements & Tor Configuration**
    *   **For:** Developer
    *   **Done:** Documented requirements (Tor service, ControlPort enabled, HashedControlPassword or CookieAuthentication set up).
2.  [ ] **Project Scaffolding & Dependency Management**
    *   **For:** Developer
    *   **Done:** Project initialized with a lockfile (e.g., `requirements.txt`, `go.mod`, or `Cargo.toml`) including a Tor controller library (like `stem` for Python) and an HTTP client.
3.  [ ] **Network Identity Data Model**
    *   **For:** Core Logic
    *   **Done:** A structured object/type that stores current IP, country, and timestamp to track rotation history.

### Phase 2: Core Logic (The "Engine")
4.  [ ] **Tor Control Port Connection Handler**
    *   **For:** Core Logic
    *   **Done:** Successful authenticated connection to the Tor ControlPort; handles connection timeouts gracefully.
5.  [ ] **IP Verification Service**
    *   **For:** User
    *   **Done:** Logic that queries multiple external "What is my IP" APIs through the Tor proxy to verify the current exit node.
    *   **Dependency:** Phase 1.
6.  [ ] **Signal Emission Logic (`NEWNYM`)**
    *   **For:** Core Logic
    *   **Done:** Function that sends the `NEWNYM` signal to Tor to request a new circuit.
    *   **Dependency:** Phase 2, Item 4.

### Phase 3: Terminal Interface & User Flow
7.  [ ] **CLI Argument Parser**
    *   **For:** User
    *   **Done:** Support for flags: `--interval` (automatic rotation), `--once` (single change), and `--check` (verify current IP).
8.  [ ] **Real-time Status Dashboard**
    *   **For:** User
    *   **Done:** A clean terminal output showing: Connection Status, Current IP, Time since last rotation, and a visual indicator of "Success" or "Failure."
9.  [ ] **Graceful Shutdown Handler**
    *   **For:** User
    *   **Done:** Pressing `Ctrl+C` cleans up connections and exits without leaving orphaned processes or hanging sockets.

### Phase 4: Robustness & "Every Corner" Testing
10. [ ] **Circuit Change Validation Loop**
    *   **For:** User (Reliability)
    *   **Done:** Logic that retries the `NEWNYM` signal if the IP hasn't actually changed after a request (handling Tor's internal rate limiting on circuit creation).
11. [ ] **Error Handling: Tor Service Down**
    *   **For:** User (Edge Case)
    *   **Done:** The tool detects if the Tor service is not running and provides a clear "How-to-fix" message instead of a stack trace.
12. [ ] **Error Handling: Network Interruption**
    *   **For:** User (Edge Case)
    *   **Done:** Tool handles local ISP disconnects by pausing and resuming IP rotation attempts once the internet returns.
13. [ ] **Automated Unit Test Suite**
    *   **For:** Developer (Quality)
    *   **Done:** 90%+ coverage of the logic responsible for parsing Tor responses and IP verification.
14. [ ] **Integration "Stress" Test**
    *   **For:** Developer (Quality)
    *   **Done:** A script that runs the tool for 1 hour with frequent rotations to ensure no memory leaks or socket exhaustion.

### Phase 5: Security, Privacy & Polish
15. [ ] **Credential Security Review**
    *   **For:** User (Privacy)
    *   **Done:** Ensure the tool never logs the ControlPort password and supports environment variables for sensitive config.
16. [ ] **DNS Leak Check Logic**
    *   **For:** User (Privacy)
    *   **Done:** Optional check to ensure the IP verification step isn't leaking the user's real DNS.
17. [ ] **Documentation & "Man" Page**
    *   **For:** User
    *   **Done:** A README explaining how to configure `torrc` to allow the tool to work, and a help command (`--help`).
18. [ ] **Binary Packaging**
    *   **For:** User
    *   **Done:** Tool is packaged for easy installation (e.g., a standalone binary or a pip/npm package).

---

### 🛠 Parallel Work Streams
*   **Stream A:** Items 1, 2, 4, 6 (Core Connection logic).
*   **Stream B:** Items 3, 5, 7 (Data and CLI interface).
*   *Stream A and B can be built simultaneously once the Data Model (Item 3) is agreed upon.*

### ⚠️ Risks & Unknowns
*   **Tor Rate Limiting:** Tor ignores `NEWNYM` signals if they are sent too frequently (usually more than once every 10 seconds). The logic must account for this "quiet period."
*   **IP Provider Reliability:** If the "What is my IP" API goes down, the tool might report a false failure.
    *   *Mitigation:* Use a list of 3-5 different providers and rotate them.
*   **OS Permissions:** On Linux/macOS, accessing Tor's ControlPort often requires specific user group permissions (e.g., `debian-tor` group). This needs clear documentation.

### 🔍 Research Needed
*   **Circuit Persistence:** Research how to force-close existing streams to ensure the new IP takes effect immediately for all applications.
*   **Platform Specifics:** Verify if the `torrc` location or default ControlPort differs significantly between Windows and Linux/Unix.

---

## Reconciliation against this repo — 2026-12-01

The list above was generated without reading the code. This table maps each item
to the actual state of `/home/kali/ip-changer` after the audit pass. **Covered**
means the capability already exists and is tested; **Fixed** means it was broken
in this pass and repaired; **Partial** means the core exists but the stated bar
is not met; **N/A** means it does not apply to a dependency-free terminal tool.

| # | Item | Status | Evidence / gap |
| --- | --- | --- | --- |
| 1 | System requirements & Tor config | Covered | `README.md`, `docs/TUTORIAL.md`, `doctor`, `scripts/configure_tor.py` |
| 2 | Scaffolding & dependency management | N/A | Deliberately stdlib-only, Python 3.10+; no lockfile or controller library needed (`control.py`, `torhttp.py` implement the protocols) |
| 3 | Network identity data model | Covered | `state.State` (last IP, timestamps, counters) + JSONL `LogWriter` |
| 4 | Control-port connection handler | Fixed | `control.py` handles cookie/password/null auth and timeouts; wrong-typed config now raises `ConfigError` instead of `TypeError` (`config.py`) |
| 5 | IP verification service | Covered | `torhttp.get_exit_ip` walks `check_urls` through SOCKS, parses JSON/plain payloads, and rejects non-Tor answers |
| 6 | NEWNYM signal | Covered | `control.Client.newnym`; SOCKS fallback for Orbot |
| 7 | CLI argument parser | Covered | `cli.py`: `run` (`--once`), `rotate`, `ip`, `status`, `panel`, `doctor`, `config`, `logs` |
| 8 | Real-time dashboard | Covered | `tui.py` curses panel + non-TTY text fallback; pty tests at five sizes |
| 9 | Graceful shutdown | Covered | SIGINT/SIGTERM handling in scheduler/daemon; `start`/`stop`/`restart`; tests |
| 10 | Circuit-change validation loop | Covered | `rotator.py` verifies the IP changed, retries SOCKS identities up to `SOCKS_ATTEMPTS`, warns when Tor reuses an exit |
| 11 | Tor service down | Covered | `doctor` + rotator return clear errors; tested failure paths |
| 12 | Network interruption | Covered | Failed rotations are logged and retried on the next interval instead of spinning or crashing (`scheduler.py`) |
| 13 | Automated unit suite, 90%+ | Partial | 86 tests pass; overall coverage 60%, core modules 75–82%, `tui.py` 30% (pty tests run in a subprocess and are not counted). The 90% bar is not met for the TUI/daemon. |
| 14 | 1-hour stress test | Not done | Needs a live Tor endpoint; this environment has none. `run --once` and daemon start/stop were smoke-tested instead. |
| 15 | Credential security review | Covered | `cli._redact` and `tui` mask passwords as `***`; config `get`/`set` redact; no password is written to logs |
| 16 | DNS leak check | Covered | Hostnames go to the SOCKS proxy as ATYP=domain so DNS resolves at Tor, not locally; regression test added (`test_torhttp.py`) |
| 17 | Documentation & help | Covered | `README.md`, `docs/`, `ipchanger --help`, panel help pager |
| 18 | Binary packaging | Partial | `install.sh` / `get.sh` / systemd unit + per-user install exist; no standalone binary or pip package |

Parallel streams, risks and research notes:

- **Streams A/B:** the repo already implements both; no coordination needed.
- **NEWNYM rate limiting:** enforced via `min_interval` (10 s, matching Tor) and validated in `scheduler.py`.
- **IP provider reliability:** `check_urls` is an ordered fallback list; the first Tor-verified answer wins.
- **Control-port permissions:** `doctor` checks group membership (primary group included after this pass) and suggests `debian-tor`.
- **Circuit persistence:** documented, not solved — existing streams keep their circuit; new connections get the new exit.
- **Platform specifics:** Linux/Termux is supported; Windows is not a target (no systemd, POSIX sockets/signals).
