# 02 — Expose and verify Resolution Set downloads through fbtk

**What to build:** CLI and installed-tool users can download a specific round's Resolution Set with the same policy, output, and error behavior as the public Python operation.

**Blocked by:** 01 — Download a Resolution Set through the public Python interface.

**Status:** ready-for-agent

- [ ] `fbtk download resolution --date YYYY-MM-DD` delegates to the public Resolution Set download operation and requires `--date`.
- [ ] Canonical dates are passed to the public operation, while missing or invalid dates fail as CLI usage errors before any download begins.
- [ ] A successful download prints `DOWNLOADED` and the canonical managed path to standard output and exits with code `0`.
- [ ] Operational failures print the existing `ERROR` form to standard error and exit with code `2`.
- [ ] Thin CLI tests cover parsing, delegation, success output, operational errors, and exit codes without duplicating package-level download-policy tests.
- [ ] An installed-wheel smoke test demonstrates that the console command downloads into an unrelated current Forecast Workspace through the existing network stub.
- [ ] Installed-package verification includes the new public operation and result type while continuing to prove that the distribution has no runtime dependencies.
- [ ] User documentation describes the CLI and Python workflows, managed workspace location, unconditional refresh behavior, outcomes, recovery expectations, public surface, and revised version-one boundaries.
- [ ] Repository formatting, linting, type checking, the full test suite, and the build workflow pass with existing Question Set and Submission Preflight behavior intact.
