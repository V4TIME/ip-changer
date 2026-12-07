# Napkin Runbook

## Curation Rules
- Re-prioritize on every read.
- Keep recurring, high-value notes only.
- Max 10 items per category.
- Each item includes date + "Do instead".

## Execution & Validation (Highest Priority)
1. **[2026-12-01] CI runs `unittest`, not pytest**
   Do instead: `python3 -m unittest discover -s tests -v`; pytest is only for coverage.
2. **[2026-12-01] Tests must not touch the real config/state**
   Do instead: point `IPCHANGER_CONFIG_DIR` and `IPCHANGER_STATE_DIR` at temp dirs.
3. **[2026-12-02] Panel pty tests must wait for the exact on-screen prompt**
   Do instead: run under `TERM=xterm-256color`, send each key only after its full label appears (for example `Jitter percent`, not `Jitter (`), and retry only environment stalls (3x).
4. **[2026-12-01] This environment has no Tor daemon or ports 9050/9051**
   Do instead: rely on mocked control/SOCKS tests; never claim a live rotation passed.
5. **[2026-12-01] The repo is deliberately stdlib-only**
   Do instead: add no runtime dependencies; use `unittest` and stdlib sockets.
6. **[2026-12-02] This VM's wall clock jumps; `time.time()` deadlines expire instantly**
   Do instead: use `time.monotonic()` for all waits/deadlines; seed test timestamps as just-issued, not `time.time() - 5`.
7. **[2026-12-02] A sandbox built from `HEAD` misses uncommitted fixes**
   Do instead: rebuild the tarball from the working tree after every change, rerun the full harness, and keep the pass count as evidence.

## Shell & Command Reliability
1. **[2026-12-01] `pipestatus` differs between zsh and bash**
   Do instead: in zsh read `${pipestatus[1]}`; in bash use `${PIPESTATUS[0]}`.
2. **[2026-12-01] `python3 -m venv` fails here (`ensurepip` missing)**
   Do instead: install test-only tools with `python3 -m pip install --user --break-system-packages`.
3. **[2026-12-01] Full suite takes ~32 s and starts background daemons**
   Do instead: allow a long timeout and always finish smoke tests with `ipchanger stop`.
4. **[2026-12-02] Sandbox installs must never touch the real home or system**
   Do instead: use `TERMUX_VERSION=1` with a custom `PREFIX`/`HOME`, `--skip-packages --no-service`, then delete the whole sandbox and verify no processes/listeners remain.

## Domain Behavior Guardrails
1. **[2026-12-01] `theme.py` is the palette source of truth**
   Do instead: change colors there and mirror them in `docs/AUDIT.md`.
2. **[2026-12-01] The panel paints no background**
   Do instead: assume the terminal background; check contrast on dark themes and note the light-theme gap.
3. **[2026-12-02] Shutdown must interrupt a rotation retry loop**
   Do instead: wire `rotator.should_stop = scheduler.stop_event.is_set`; make retry/verification waits wake and return a cancelled result.
4. **[2026-12-07] Config validation must cover every field, and URLs at every hop**
   Do instead: type-check string fields, reject a bad scheme/host/port in `Config.validate`, and repeat URL validation in `http_get` for redirects; `urlsplit(...).port` raises `ValueError`.
5. **[2026-12-01] Session uptime must reset per daemon run**
   Do instead: set `started_at` and clear `next_rotation` in `Scheduler.run`, `cmd_run`, and `daemon.start`.
6. **[2026-12-01] `doctor` must count the primary group as `debian-tor`**
   Do instead: include `os.getgid()` and `os.getegid()` in `_group_names()`.
7. **[2026-12-01] SOCKS rotation is per-identity, not global**
   Do instead: use a fresh username/password per attempt and send hostnames as ATYP=domain so DNS resolves at Tor.
8. **[2026-12-01] Tor ignores NEWNYM more often than every 10 s**
   Do instead: keep `min_interval` at 10 s and reject shorter intervals with a clear error.
9. **[2026-12-02] Every network read needs a cap, not just the body**
   Do instead: bound content-length, chunked bodies, decompression output and chunk-size/trailer lines; reject negative lengths.
10. **[2026-12-02] Corrupt state/PID input must degrade, never crash**
   Do instead: reset non-UTF-8/wrong-typed state to defaults, reject non-UTF-8 config with `ConfigError`, and remove unreadable/stale PID files in `running_pid`.

## User Directives
1. **[2026-12-01] User wants an exhaustive audit, maximum tests, and fixes**
   Do instead: exercise every CLI command and panel size, fix bugs found, and record evidence.
2. **[2026-12-01] User wants every applicable skill used**
   Do instead: apply napkin, ponytail, and free-todo; skip only skills that clearly do not fit.
