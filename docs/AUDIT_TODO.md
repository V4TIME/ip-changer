# Audit fix list — 2026-12-02

Status: **all confirmed defects fixed, tested and rechecked.** Ticks are only
placed after the fix ran in both the unit suite and the end-to-end sandbox.

## Confirmed defects (fixed)

- [x] 1. `config.load_config` crashed with `UnicodeDecodeError` on a config file
      that is not valid UTF-8. Now raises `ConfigError`.
      Evidence: `tests/test_config.py::test_non_utf8_config_is_a_config_error`.
- [x] 2. `StateStore.load` crashed with `UnicodeDecodeError` on a state file
      that is not valid UTF-8. Now returns a default `State`.
      Evidence: `tests/test_state.py::test_non_utf8_state_falls_back_to_defaults`.
- [x] 3. `State.from_dict` accepted wrong-typed values from valid JSON (for
      example `total_rotations: "x"`), which later broke rotation. Invalid
      fields are now dropped.
      Evidence: `tests/test_state.py::test_wrong_typed_fields_are_dropped`,
      `test_valid_fields_survive_a_mixed_record`.
- [x] 4. `Config.validate` only type-checked `log_enabled`; `verify`,
      `wait_for_change` and `require_tor` accepted strings as truthy. All four
      boolean fields are now checked.
      Evidence: `tests/test_config.py::test_boolean_fields_reject_strings`.
- [x] 5. `ensure_private_dir` chmodded an existing shared parent such as `/tmp`
      to `0700`. It now tightens only directories the app creates and rejects a
      file in place of a directory.
      Evidence: `tests/test_state.py::PrivateDirTests`;
      sandbox `Edges :: a custom --config leaves a shared parent alone`.
- [x] 6. `LogWriter.append` created the log with the default umask before
      chmodding it. It is now created `0600` in one `os.open` call.
      Evidence: `tests/test_state.py::test_new_log_is_private_from_creation`;
      sandbox `Edges :: new logs are private from creation`.
- [x] 7. HTTP response bodies were unbounded (content-length, chunked and
      no-length paths). There is now a 1 MiB cap, including bounded gzip/deflate
      decompression.
      Evidence: `tests/test_torhttp.py::BoundedBodyTests`.
- [x] 8. A negative `Content-Length` was accepted and truncated the body. It is
      now rejected with `IPCheckError`.
      Evidence: `tests/test_torhttp.py::test_negative_content_length_is_rejected`.
- [x] 9. Regression tests for items 1–8 were added.
      Evidence: `tests/test_state.py` (new), `tests/test_config.py`,
      `tests/test_torhttp.py`.
- [x] 10. `SECURITY.md`, `AUDIT.md` and `CHANGELOG.md` describe the new limits
      and failure paths.
- [x] 11. `get.sh` leaked curl's exit status (for example `7`) when the download
      failed. It now prints `download failed: <url>` and exits `1`.
      Found by the sandbox. Evidence:
      `Bootstrap :: get.sh fails when the download is missing`.
- [x] 12. A corrupt or dead PID file was ignored but never removed, so it stayed
      on disk forever. `running_pid` now removes unreadable and stale files.
      Found by the sandbox. Evidence: `tests/test_state.py::PidFileTests`;
      sandbox `Edges :: a corrupt pid file is cleaned up`.
- [x] 13. The chunked HTTP reader buffered chunk-size and trailer lines without
      a limit, so a hostile check endpoint could grow memory without bound.
      Found by the follow-up self-audit. Lines are now capped at 8 KiB.
      Evidence: `tests/test_torhttp.py::test_oversized_chunk_header_is_rejected`,
      `test_oversized_chunk_trailers_are_rejected`.

## Recheck

- [x] `python3 -m unittest discover -s tests` — 108 passed.
- [x] `python3 -m pytest -q` — 108 passed, 36 subtests passed.
- [x] `python3 -m compileall -q ipchanger scripts` — clean.
- [x] `bash -n install.sh uninstall.sh get.sh` — clean.
- [x] Disposable install sandbox — **165/165 checks passed**
      (download → install → every CLI/panel/daemon/log/doctor/installer path →
      uninstall), including fake SOCKS/control servers and failure edges.
- [x] Sandbox deleted; no processes, listeners or repo references left.

## Auditor claims rejected after verification

- [!] `control.py` `scheduler_loop` uses `failures` before assignment — no such
      function or variable exists.
- [!] `rotator.py` is "truncated mid-file" — artifact of the review chunk
      boundary, not the source.
- [!] `socks5_connect` closes an unassigned `sock` — `sock` is assigned before
      the outer `try`.
- [!] `tui._prompt` raises a decode error — it decodes with `errors="replace"`.
- [!] `tui._prompt` gets a negative `getstr` width — `max(10, ...)` prevents it.
- [!] `_start_job` has a thread race — the panel calls it from one thread.
- [!] `render_text_dashboard` crashes on corrupt state — `StateStore.load`
      already falls back; item 2 extends that to non-UTF-8 bytes.
- [!] `state.update` read-modify-write race — not used outside tests.
- [!] HTTP check URLs leak the real IP — requests go through Tor; the shipped
      defaults are HTTPS.
- [!] `get.sh` has no checksum — it fetches over HTTPS from GitHub; a checksum
      needs a published release artifact.
- [!] `wait_for_tor` must abort the install — the warning is intentional for
      external Tor/Orbot; the daemon retries.
- [!] torrc backup name collision — the installer runs it once under `set -e`.
- [!] `total_rotations` increments when the IP is unchanged — intentional;
      `changed` and the warning are recorded in the same result.
- [!] `config set auth_method password` should work before a password exists —
      `Config.validate` deliberately rejects an unusable configuration. The
      supported order (password first) is now documented in `README.md` and
      `docs/TUTORIAL.md`.

## API auditor notes

FreeLLMAPI was used for review only; no model wrote code. The named models
(`claude-*`, `gpt-*`, `gemini-*`, `glm-*`, `qwen*`, `deepseek-*`, `kimi-*`,
`grok-*`) returned `429`/`402` (`out_of_credits`, cooldown ~24h). Only the
`auto` and `fusion` routers answered. Their 54 findings were checked against the
source; the confirmed ones are items 1–9 and the rest are the rejected table
above. The sandbox and the follow-up self-audit added items 11–13.
