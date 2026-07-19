# 01 — Download the latest Question Set end to end

**What to build:** A forecaster can install the toolkit, run the latest Question Set download from any forecasting repository through either Python or `fbtk`, and receive a verified canonical dated file inside the current Forecast Workspace.

**Blocked by:** None — can start immediately.

**Status:** ready-for-agent

- [x] The project installs on Python 3.12 or newer as the `forecastbench-toolkit` distribution, exposes the `forecastbench_toolkit` import namespace, and installs the sole `fbtk` executable.
- [x] Calling package-level `download_question_set()` without a date downloads the latest published LLM Question Set and returns `QuestionSetDownload(status=DOWNLOADED, path=<canonical local path>)`.
- [x] Running `fbtk download question` performs the same operation, prints a concise status and path, and exits with code `0`.
- [x] The latest upstream pointer is resolved and the verified Question Set is stored under the canonical dated filename in the current Forecast Workspace's hidden Question Set store, never relative to the toolkit installation.
- [x] HTTP success, JSON readability, required round metadata, and canonical dated identity are verified before the file becomes visible at its destination.
- [x] Installation of a newly downloaded Question Set is atomic and cannot leave a partial canonical file after interruption or failure.
- [x] Operational failures are exposed through the single public `ToolkitError` rather than an internal exception hierarchy.
- [x] Behavioral tests exercise the package-level function through a private fake GitHub source and a real temporary current working directory; thin CLI tests cover the command, output, and exit code.
- [x] Runtime functionality introduced by this ticket uses only the Python standard library.
