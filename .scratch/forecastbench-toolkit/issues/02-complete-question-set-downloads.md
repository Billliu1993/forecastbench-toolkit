# 02 — Complete historical and idempotent Question Set downloads

**What to build:** A forecaster can safely download a specific historical Question Set or repeat any Question Set download without corrupting or silently replacing workspace data.

**Blocked by:** 01 — Download the latest Question Set end to end.

**Status:** ready-for-agent

- [ ] Calling `download_question_set()` with a Python date downloads that historical round, and `fbtk download question --date YYYY-MM-DD` provides the equivalent CLI behavior.
- [ ] An explicit date must agree with the verified embedded Question Set metadata and canonical filename; disagreement fails without installing content.
- [ ] Repeating a download whose canonical destination contains byte-identical content returns `ALREADY_PRESENT` and the existing path without rewriting the file.
- [ ] If the canonical destination contains different content, the operation raises `ToolkitError` and preserves the existing file byte for byte.
- [ ] Version one exposes no force-overwrite option through Python or the CLI.
- [ ] Malformed upstream JSON, missing or invalid metadata, noncanonical content, HTTP failures, and filesystem failures produce operational failure without leaving a partial canonical file.
- [ ] Invalid CLI date syntax is reported as usage error with exit code `2`; download operational failures also exit with code `2` and successful or already-present downloads exit with code `0`.
- [ ] Historical Question Sets containing legacy combination identifiers may be downloaded and cached even though Submission Preflight does not support those identifiers.
- [ ] Package-level behavioral tests cover latest and historical success, metadata mismatch, identical-content idempotency, conflict preservation, malformed responses, HTTP failure, filesystem failure, and atomic-write behavior.
