# FreeLLMAPI todo list

Generated: 2026-11-29 00:08

## Request (verbatim)

> Audit our app. Context: the app is IP Changer at /home/kali/ip-changer. It is a terminal/Termux Python tool that rotates the Tor exit IP through the Tor control port or SOCKS identity isolation. It has a curses panel, CLI, doctor, installer, systemd/Termux services, docs and tests. It is not a VPN and does not route other apps. Audit it from the customer's point of view: setup friction, real bugs, missing parts, documentation, tests, packaging and release.

### Phase 1: Environment, Dependencies & Installer Audit (Setup Fundamentals)

- [ ] 1. **Audit Dependency Matrix across Kali Linux and Termux**
  - **Who it is for:** End users installing on desktop Kali or mobile Termux (Android).
  - **What "done" looks like:** A matrix verifying Python version requirements (e.g., 3.9+), external packages (`stem`, `requests`, `curses`/`windows-curses`), and OS-level requirements (`tor`, `curl`, `net-tools`). Missing dependencies in either environment fail fast with clear install instructions rather than raw stack traces.
  - **Dependencies:** Access to `/home/kali/ip-changer`.
  - **Parallelism:** Can run in parallel with Task 2.
  - **Risks & Research:** Termux standard repositories frequently rename or change python/tor library paths; audit whether native C-extensions in dependencies break on `aarch64` Termux without compilation tools.

- [ ] 2. **Audit Shell Installer Scripts (`install.sh`, setup hooks)**
  - **Who it is for:** New users expecting a one-line setup.
  - **What "done" looks like:** Complete review of the installation script checking for: non-interactive execution support, privilege escalation etiquette (proper `sudo` handling on Kali vs. refusal/no-sudo on Termux), idempotence (re-running does not corrupt configs), and clean rollback on failure.
  - **Dependencies:** None.
  - **Parallelism:** Can run in parallel with Task 1.
  - **Risks & Research:** Research how the installer detects Termux (`$PREFIX` presence vs. checking kernel release) to avoid running `sudo` or standard system directory writes on Android.

- [ ] 3. **Audit Tor Daemon Configuration Provisioning**
  - **Who it is for:** Operators whose local Tor configuration conflicts with the app's needs.
  - **What "done" looks like:** Verification of how the tool configures `/etc/tor/torrc` (Kali) or `$PREFIX/etc/tor/torrc` (Termux). The installer must not clobber existing user configurations, must safely configure `ControlPort`, `CookieAuthentication`, or `HashedControlPassword`, and must handle group permissions (e.g., `debian-tor` group membership on Kali).
  - **Dependencies:** Task 1, Task 2.
  - **Parallelism:** Sequential after installer analysis.
  - **Risks & Research:** Risk of leaving Tor control ports open without authentication on network interfaces other than `127.0.0.1`.

---

### Phase 2: Core Logic & Tor Interaction Audit (Data Model & Rotation)

- [ ] 4. **Audit Control Port Protocol Implementation**
  - **Who it is for:** Users relying on `SIGNAL NEWNYM` for instantaneous circuit rotation.
  - **What "done" looks like:** Comprehensive review of control port socket communication: proper authentication handshake handling (null auth, password auth, cookie auth), handling of rate limits (Tor's 10-second `NEWNYM` throttle), and clean connection teardown without leaving dangling sockets.
  - **Dependencies:** Phase 1.
  - **Parallelism:** Can run in parallel with Task 5.
  - **Risks & Research:** Users often believe `SIGNAL NEWNYM` immediately switches the IP for an active connection; audit whether the app explains that existing long-lived TCP streams persist on the old circuit.

- [ ] 5. **Audit SOCKS5 Identity Isolation Logic**
  - **Who it is for:** Users operating in environments where the control port is disabled, restricted, or blocked.
  - **What "done" looks like:** Verification that SOCKS5 credentials (username/password authentication used as an isolation token via `IsolateSOCKSAuth`) properly generate distinct circuits per session/request without requiring elevated control port permissions.
  - **Dependencies:** Phase 1.
  - **Parallelism:** Can run in parallel with Task 4.
  - **Risks & Research:** Unknown if the tool falls back gracefully between Control Port and SOCKS isolation, or if failure in one causes an unhandled crash.

- [ ] 6. **Audit External IP Verification & Circuit Validation Engine**
  - **Who it is for:** Users needing guaranteed confirmation that their outbound exit node has changed.
  - **What "done" looks like:** Inspection of the outbound verification requests: audit of the remote IP-echo endpoints used (must rotate endpoints, avoid single points of failure, use HTTPS, and not leak DNS queries outside Tor). Validates timeout handling, backoff strategy, and false-positive detection when exit nodes are degraded.
  - **Dependencies:** Tasks 4, 5.
  - **Parallelism:** Sequential.
  - **Risks & Research:** Privacy risk: Querying cleartext HTTP echo services or hammering a single commercial IP API can leak user activity or lead to IP bans.

---

### Phase 3: Diagnostic & Interface Audit (CLI, Curses UI, Doctor)

- [ ] 7. **Audit the `doctor` Subcommand for Completeness and Actionability**
  - **Who it is for:** Users troubleshooting broken setups or failed rotations.
  - **What "done" looks like:** The `doctor` command correctly checks: Tor process state, port accessibility (`9050`/`9051`/`9052`), authentication key readability, internet connectivity through Tor vs. direct, and write permissions for logs/PID files. Output must suggest exact remediation commands for both Kali and Termux.
  - **Dependencies:** Phase 2.
  - **Parallelism:** Can run in parallel with Tasks 8 and 9.
  - **Risks & Research:** Check if `doctor` correctly distinguishes between "Tor is dead" vs. "Tor is bootstrapping" vs. "Authentication denied".

- [ ] 8. **Audit Command-Line Interface (CLI) Ergonomics and Scriptability**
  - **Who it is for:** Power users automating rotation in scripts, cron jobs, or pipelines.
  - **What "done" looks like:** Verification of argument parsing: support for non-interactive modes (`--interval`, `--once`, `--quiet`, `--json`), standard exit codes (0 for success, distinct non-zero integers for auth error, network failure, config error), and output routing (stdout for machine data, stderr for warnings/errors).
  - **Dependencies:** Phase 2.
  - **Parallelism:** Can run in parallel with Task 7.
  - **Risks & Research:** Auditing whether signals (`SIGINT`, `SIGTERM`) exit cleanly without leaving terminal cursor state corrupted.

- [ ] 9. **Audit the Curses TUI Across Multiple Screen Sizes & Touch Keyboards**
  - **Who it is for:** Interactive terminal users on Kali terminals and small mobile screens via Termux.
  - **What "done" looks like:** Curses interface handles terminal resizing (`KEY_RESIZE`) gracefully without crashing, supports minimum dimensions (e.g., 80x24 down to mobile views), renders legible text in both dark/light palettes, and avoids high CPU utilization loops while refreshing stats.
  - **Dependencies:** Phase 2.
  - **Parallelism:** Can run in parallel with Tasks 7 and 8.
  - **Risks & Research:** Termux terminal emulators often handle curses color pairs and resize events differently than standard X11/Wayland terminals (e.g., virtual keyboard popups triggering resize events).

---

### Phase 4: Service Management & Background Execution Audit

- [ ] 10. **Audit Systemd Service Integration (Kali)**
  - **Who it is for:** Kali users running the tool as an unattended background daemon.
  - **What "done" looks like:** Service unit files inspected for: proper execution user (non-root execution where possible), security sandboxing directives (`ProtectSystem`, `PrivateTmp`), correct restart policies (`Restart=on-failure`), and clean log routing to `journald`.
  - **Dependencies:** Phase 3.
  - **Parallelism:** Can run in parallel with Task 11.
  - **Risks & Research:** If the service runs as a restricted user, research whether it retains access to read the Tor control auth cookie (`/run/tor/control.authcookie`).

- [ ] 11. **Audit Termux-Services / Background Script Integration (Termux)**
  - **Who it is for:** Android/Termux users needing rotation while the app is backgrounded.
  - **What "done" looks like:** Review of the runit/termux-services scripts: verification of wakelock handling (`termux-wake-lock`), process supervision without systemd, and handling of Android battery optimization kills.
  - **Dependencies:** Phase 3.
  - **Parallelism:** Can run in parallel with Task 10.
  - **Risks & Research:** Android OS aggressive RAM managers kill long-running Python background processes unless explicitly locked and foregrounded.

- [ ] 12. **Audit PID Management, Concurrency & State Locking**
  - **Who it is for:** All users running multiple sessions or service instances.
  - **What "done" looks like:** File locking (`flock`) and PID file mechanics audited to ensure that two instances (e.g., Curses UI and background service) do not concurrently fight over the Tor Control port with conflicting timers.
  - **Dependencies:** Tasks 10, 11.
  - **Parallelism:** Sequential.
  - **Risks & Research:** Stale PID files remaining after system crashes or phone reboots preventing the tool from restarting.

---

### Phase 5: Privacy, Security & Misconception Guardrails Audit

- [ ] 13. **Audit "Not a VPN" User Education and Leak Prevention**
  - **Who it is for:** End users at risk of false security assumptions.
  - **What "done" looks like:** Verification that both UI and documentation explicitly communicate that system-wide traffic is *not* tunneled. Audit whether the tool warns users about local DNS leaks, WebRTC leaks in browsers, and provides instructions on configuring applications (e.g., browser proxy settings, `proxychains`, `curl --socks5`) to actually use the SOCKS port.
  - **Dependencies:** Phase 3.
  - **Parallelism:** Can run in parallel with Task 14.
  - **Risks & Research:** High legal/privacy risk if users assume running `ip-changer` automatically anonymizes their general browser, torrent, or shell activity.

- [ ] 14. **Audit Credential and Secret Handling in Codebase**
  - **Who it is for:** System security and privacy-sensitive operators.
  - **What "done" looks like:** Codebase audit ensuring: no hardcoded Tor passwords or tokens, control port passwords are not visible in process listings (`ps aux`), temporary files containing cookies are created with strict permissions (`0600`), and logs do not dump sensitive local machine environment data.
  - **Dependencies:** Phase 2.
  - **Parallelism:** Can run in parallel with Task 13.
  - **Risks & Research:** Log files accumulating IP history over time could constitute an audit trail that undermines operational privacy.

---

### Phase 6: Automated Testing & Verification Audit

- [ ] 15. **Audit Unit Test Coverage and Test Isolation**
  - **Who it is for:** Maintainers and developers reviewing code health.
  - **What "done" looks like:** Review existing tests in `/home/kali/ip-changer/tests`: verify mocking of Tor sockets, stem controllers, and network echo requests so tests run quickly offline without requiring a running Tor daemon or internet access.
  - **Dependencies:** Phase 2, Phase 3.
  - **Parallelism:** Can run in parallel with Task 16.
  - **Risks & Research:** If tests require a live Tor daemon, CI/CD pipelines will fail intermittently due to Tor network latency.

- [ ] 16. **Audit Integration & End-to-End Test Suite**
  - **Who it is for:** Maintainers validating cross-platform support.
  - **What "done" looks like:** Evaluation of integration tests: validation that tests verify real circuit creation and IP switching against an ephemeral local Tor daemon instance; tests assert expected behavior for both ControlPort and SOCKS isolation modes.
  - **Dependencies:** Task 15.
  - **Parallelism:** Sequential after Task 15.
  - **Risks & Research:** Research how to run headless curses tests without throwing terminal-not-found (`_curses.error: setupterm: could not find terminfo database`) errors in CI.

---

### Phase 7: Packaging, Documentation & Release Polish Audit

- [ ] 17. **Audit User Documentation, Quickstart Guides, and Manpages**
  - **Who it is for:** Novice and advanced users consulting `README.md`, manpages, or `--help`.
  - **What "done" looks like:** Audit of documentation files for: step-by-step Kali setup, step-by-step Termux setup (explaining Android permissions), architecture diagram of ControlPort vs SOCKS, proxy usage examples (`curl`, Python, browser), and clear troubleshooting FAQ derived from the `doctor` command findings.
  - **Dependencies:** Phases 3, 4, 5.
  - **Parallelism:** Can run in parallel with Task 18.
  - **Risks & Research:** Outdated instructions regarding Termux package mirrors and package names (`tor` vs `tor-arm`).

- [ ] 18. **Audit Packaging Standards and Clean Release Pipeline**
  - **Who it is for:** Package distributors, maintainers, and end users installing via standard tooling.
  - **What "done" looks like:** Verification of `pyproject.toml` / `setup.cfg` packaging metadata: clean entry points for CLI binaries, proper file inclusion (non-python files like service units, manpages, default configs), absence of development artifacts, clean uninstallation mechanics, and explicit licensing info.
  - **Dependencies:** Phases 1–6.
  - **Parallelism:** Sequential final step.
  - **Risks & Research:** Ensure uninstaller cleanly removes created systemd units and does not orphan background Tor instances or altered global configurations.

---

## Reconciliation

Audited against the repository on 2026-11-29. "Better in mine" means the
generated item assumed a dependency or architecture this project does not use.

| FreeLLMAPI item | Status | Notes |
| --- | --- | --- |
| 1. Dependency matrix | Covered | Python 3.10+ standard library only; no `stem`, `requests` or `windows-curses`. Installer checks Python and Tor and fails with a clear message. |
| 2. Installer scripts | Fixed | Added `--mode`, `--skip-packages`, early interval/mode validation, Python fallback, primary-group handling, `__pycache__` cleanup, clearer PATH hint. `--dry-run` is side-effect free. |
| 3. Torrc provisioning | Covered | Managed block, timestamped backup, `tor --verify-config`, loopback-only control port, cookie auth, group detection. User torrc is never replaced. |
| 4. Control-port protocol | Covered | `auto`/`cookie`/`password`/`null`, 10-second NEWNYM throttle, clean close, focused tests. |
| 5. SOCKS isolation | Fixed | Auth-only negotiation prevents a proxy from silently dropping credentials; `auto` fallback; regression tests and a live Tor rotation. |
| 6. Exit-IP verification | Covered | HTTPS endpoints, failover, DNS resolved through SOCKS, Tor status checked. One accepted risk: a redirect to plain HTTP is followed. |
| 7. `doctor` | Fixed | Reports mode, downgrades a closed control port to `WARN` when SOCKS is allowed, missing Tor binary to `WARN` when an endpoint works, and an absent systemd unit to `INFO`. |
| 8. CLI ergonomics | Covered | `--json` on status/rotate/ip/config, distinct exit codes (0/1/2), machine output on stdout and errors on stderr. No `--quiet`; not needed for the documented use. |
| 9. Curses TUI | Covered | Compact layout, resize redraws, 200 ms poll, pty tests at 100×30 and 60×18, non-TTY fallback. Touch-keyboard behavior was not tested on a phone. |
| 10. systemd | Fixed | Correct user/primary group, sandboxing, restart policy, and optional `ReadWritePaths` so the first start cannot fail on missing state dirs. |
| 11. Termux services | Covered | `termux-services` is optional, boot script fallback, wake-lock in the boot script. Android battery optimization is outside the tool's control. |
| 12. PID and locking | Covered | `flock` serializes rotations, stale PIDs are removed, daemon and manual rotation cannot race. |
| 13. Not-a-VPN education | Covered | README, panel, help, tutorial and audit all state that only apps using the SOCKS proxy benefit. |
| 14. Credential handling | Covered | Config and logs are `0600`, passwords are redacted from output, and secrets are not placed in process arguments. |
| 15. Unit tests | Covered | 71 tests run offline with fake control/SOCKS/HTTP servers. |
| 16. Integration/E2E | Partially covered | Live Tor rotations were run manually for control, SOCKS and auto. CI has no Tor daemon, so this is not automated. |
| 17. Documentation | Covered | README, tutorial, browser setup, architecture, audit, changelog and installer help were updated for 1.3.2. |
| 18. Packaging | Partially covered | `pyproject.toml` ships the Python package and entry point; the installer ships the systemd unit, docs and scripts. A pure `pip install` does not install a service, by design. |

### Where this build is better

- No third-party runtime dependencies, so there is no `stem`/`requests`/C-extension
  matrix to break on Termux.
- DNS is resolved by the SOCKS proxy, not locally, so the verification path does
  not leak lookups outside Tor.
- The SOCKS path was proven against a real Tor with its control port closed, and
  the auth negotiation is now explicit instead of relying on proxy preference.
- The repository ships no Android APK and makes no VPN claim, so there is no
  misleading artifact to maintain or explain.
