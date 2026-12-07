# Audit fix list — 2026-12-07

Status: **all confirmed defects fixed, tested and rechecked.** Ticks are only
placed after the fix ran in both the unit suite and the end-to-end sandbox.
The 2026-12-02 pass is recorded in `docs/AUDIT.md`; its checklist was completed
(165/165 sandbox checks) and is superseded by this one.

## Confirmed defects (fixed)

- [x] 1. `config set check_urls '["http://127.0.0.1:99999/ip"]'` succeeded, then
      the next `ip`/`rotate` crashed with an uncaught
      `ValueError: Port out of range 0-65535` from `urlsplit(...).port`.
      `Config.validate` now rejects a malformed scheme/host/port (including
      port 0), and `http_get` converts malformed URLs and redirect `Location`
      values into `IPCheckError` for every hop.
      Evidence: `tests/test_config.py::test_invalid_check_urls_are_rejected`,
      `tests/test_torhttp.py::test_malformed_urls_are_ipcheck_errors`,
      `test_malformed_redirect_is_an_ipcheck_error`; sandbox
      `config set rejects an out-of-range check URL port`,
      `saved malformed check URL is a clean ConfigError`,
      `malformed redirect is a clean error`.
- [x] 2. A response shorter than its `Content-Length` was silently accepted and
      parsed, so a truncated plain-text IP could be reported as a different
      address. It now raises `IPCheckError`.
      Evidence: `tests/test_torhttp.py::test_truncated_content_length_is_rejected`;
      sandbox `truncated Content-Length is a clean error`.
- [x] 3. A response without `Content-Length`/chunking returned whatever had
      arrived when the socket read timed out, again risking a truncated IP.
      A read timeout is now an error instead of a successful end of body.
      Evidence: `tests/test_torhttp.py::test_body_read_timeout_is_an_error`.
- [x] 4. `daemon.stop` waited only for PID liveness and then sent `SIGKILL`
      unconditionally. If the daemon exited and the kernel reused its PID, the
      unrelated process could be killed. The wait loop now re-checks
      `is_our_process(pid)`, and `SIGKILL` is only sent while the command line
      still belongs to IP Changer.
      Evidence: `tests/test_daemon.py::test_stop_does_not_sigkill_a_reused_pid`,
      `test_stop_sigkills_a_daemon_that_ignores_sigterm`; sandbox daemon
      lifecycle and panel start checks.
- [x] 5. `config reset` loaded the existing config first, so a corrupt or
      invalid file could not be reset; the only recovery was deleting it by
      hand. Reset now writes defaults without loading the broken file.
      Found by the sandbox. Evidence:
      `tests/test_cli.py::test_config_reset_recovers_a_corrupt_file`;
      sandbox `config reset recovers a corrupt file`.
- [x] 6. A check URL whose host has an over-long IDNA label raised an uncaught
      `UnicodeEncodeError` inside `_encode_socks_address`. It now becomes a
      `ProxyError` (caught by `get_exit_ip`) with a clear message.
      Found by the follow-up self-audit. Evidence:
      `tests/test_torhttp.py::test_hostnames_are_sent_to_the_proxy_for_dns`;
      focused fake-proxy repro: exit `1`, no traceback,
      `invalid SOCKS5 hostname`.
- [x] 7. Regression tests for items 1–6 were added to the config, torhttp,
      daemon and CLI suites.

## Recheck

- [x] `python3 -m unittest discover -s tests` — 116 passed.
- [x] `python3 -m pytest -q` — 116 passed, 48 subtests passed.
- [x] `python3 -m compileall -q ipchanger scripts tests` — clean.
- [x] `bash -n install.sh uninstall.sh get.sh` — clean.
- [x] Disposable download/install/use sandbox — **127/127 checks passed**:
      `get.sh` download and failure paths, Termux-style install, every CLI
      command and config/log edge, fake SOCKS5/control success paths, control
      and SOCKS rotation, daemon lifecycle, panel views and key actions, HTTP
      failure paths, and uninstall/`--purge`. This ran after items 1–5; item 6
      was added by the follow-up self-audit and verified with the focused
      fake-proxy repro above.
- [x] Sandbox deleted; no sandbox processes, no listeners on 9050/9051, no
      sandbox paths in the repo, and the real home untouched.

## Auditor claims rejected after verification

- [!] `atomic_write_text` leaks the `mkstemp` descriptor — the descriptor is
  owned by `os.fdopen` and closed by its `with` block; the `finally` also
  unlinks the temporary file on failure.
- [!] `_bounded_decompress` must raise on a corrupt gzip/deflate body — it
  deliberately falls back to the raw bytes, and the response then fails safely
  during IP parsing. Raising here would add no protection.

## API auditor notes

FreeLLMAPI was used for review only; no model wrote code. The named models
(`claude-*`, `gpt-*`, `gemini-*`, `glm-*`, `qwen*`, `deepseek-*`, `kimi-*`,
`grok-*`) still returned `429` (`out_of_credits`) or `503` (no provider key).
Only the `auto` and `fusion` routers answered. They reported no findings in
`daemon.py`, `state.py`, `rotator.py`, `control.py`, `doctor.py` or `cli.py`;
the two `torhttp.py` findings they did report became items 2 and 3 above.
