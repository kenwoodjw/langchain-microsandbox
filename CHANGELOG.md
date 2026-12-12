# Changelog

## 0.1.0 - 2026-12-13

- **Breaking change:** `write` and `awrite` now overwrite existing files.
- **Breaking change:** `glob` and `aglob` now return absolute file paths
  and omit directories, following Deep Agents `BaseSandbox`.
- Continue batch uploads and downloads after individual failures. Inspect
  each result's `error` field for details.
- Disable the SDK command timeout when the default or per-call timeout is zero.
- Add per-instance `enable_capture_offload` and `grep_exclude_dirs` options
  and require Deep Agents 0.7.25 or later in the 0.7 series.

## 0.0.2 - 2026-08-24

- Match the current sandbox standard contract by refusing to overwrite files.
- Return relative `glob` matches and include matching directories.
- Propagate unknown Microsandbox filesystem errors instead of normalizing them
  into retryable operation results.
- Run the complete `SandboxIntegrationTests` suite on self-hosted microVM
  runners.

## 0.0.1 - 2026-08-23

- Add `MicrosandboxSandbox`, a current Deep Agents `BaseSandbox` adapter for
  existing `microsandbox.Sandbox` instances.
- Support native async and event-loop-safe synchronous command execution.
- Support native file upload and download with ordered per-file results.
- Normalize command timeouts and file operation errors.
