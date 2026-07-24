# 01 — Download a Resolution Set through the public Python interface

**What to build:** A Python caller can download a specific round's Resolution Set into the current Forecast Workspace with verified round identity and safe managed replacement.

**Blocked by:** None — can start immediately.

**Status:** ready-for-agent

- [x] The supported package surface exposes `download_resolution_set` and a Resolution Set-specific immutable result containing `DownloadStatus.DOWNLOADED` and the canonical managed path.
- [x] The operation requires a Forecast Due Date, requests the exact canonical `<forecast_due_date>_resolution_set.json` artifact from ForecastBench's Resolution Set collection, and stores it in the Resolution Set collection of the current Forecast Workspace.
- [x] Downloaded content is accepted only when it is standard JSON with an object envelope, a canonical `forecast_due_date` matching the requested round, the corresponding canonical `question_set`, and a list-valued `resolutions` field.
- [x] Resolution rows remain opaque: unresolved rows, arbitrary row contents, and compatible additional envelope fields are accepted.
- [x] Envelope validation completes before the managed destination is modified.
- [x] Every successful call atomically replaces the canonical destination and returns `DOWNLOADED`, including when existing bytes are identical; Resolution Set download does not return `ALREADY_PRESENT` or introduce an `UPDATED` status.
- [x] Network, HTTP, validation, and filesystem failures raise `ToolkitError`, preserve an existing managed Resolution Set, and leave no partial canonical artifact.
- [x] The operation neither requires nor implicitly downloads the corresponding Question Set.
- [x] Existing Question Set download behavior remains unchanged, and the package retains its zero-runtime-dependency contract.
- [x] Behavioral tests exercise the public operation through a fake source and temporary current Forecast Workspace, covering successful download, replacement, envelope failures, failure preservation, permissive row handling, and Question Set regressions without testing private helpers directly.
