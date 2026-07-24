# Download Resolution Sets

Status: ready-for-agent

## Problem Statement

ForecastBench participants can use the toolkit to download the Question Set for a round, but they cannot use it to download ForecastBench's corresponding Resolution Set. They must locate and copy Resolution Sets manually, which bypasses the toolkit's Forecast Workspace conventions, public Python interface, CLI error handling, and protection against partial or mismatched artifacts.

## Solution

Add a round-specific Resolution Set download operation to both the public Python interface and the `fbtk` CLI. The participant supplies the round's Forecast Due Date, and the toolkit downloads the corresponding upstream Resolution Set, verifies that its envelope identifies the requested round, and atomically replaces the canonical managed copy in the current Forecast Workspace.

## User Stories

1. As a ForecastBench participant, I want to download a Resolution Set with `fbtk`, so that I do not need to locate and copy it manually.
2. As a ForecastBench participant, I want to identify the Resolution Set by Forecast Due Date, so that the download refers to the same round identity used by Question Sets.
3. As a CLI user, I want the Forecast Due Date to be required, so that the command never guesses which published Resolution Set I intended.
4. As a CLI user, I want invalid date syntax rejected before any network request, so that invocation mistakes are immediate and clear.
5. As a Python user, I want a package-level Resolution Set download function, so that applications do not need to invoke a subprocess.
6. As a Python user, I want the operation to return its status and canonical path, so that I can compose it with other workflow steps.
7. As a participant working outside the toolkit repository, I want the Resolution Set stored in my current Forecast Workspace, so that installed and source-checkout usage behave identically.
8. As a participant, I want Resolution Sets stored in a dedicated managed collection, so that they are clearly separated from Question Sets and participant-authored Forecast Sets.
9. As a participant, I want the local filename to preserve ForecastBench's canonical upstream filename, so that round identity is visible and interoperable.
10. As a participant, I want the downloader to fetch the exact dated upstream artifact, so that it does not depend on directory enumeration or a nonexistent latest pointer.
11. As a participant refreshing results, I want a newer upstream version to replace the managed local Resolution Set, so that progressively published resolutions become available locally.
12. As a participant favoring a simple refresh contract, I want every successful download to replace the managed destination even when its bytes are unchanged, so that the operation has one successful write path.
13. As an automation author, I want every successful Resolution Set refresh to report `DOWNLOADED`, so that I do not need to handle Resolution Set-specific cache statuses.
14. As an automation author, I want successful CLI downloads to exit with code zero and print the status and canonical path, so that the command composes with scripts like the existing Question Set command.
15. As an automation author, I want operational failures written to standard error with the toolkit's operational-error exit code, so that they are distinguishable from successful downloads.
16. As a participant with an existing valid local Resolution Set, I want a failed network request to leave it untouched, so that a refresh failure does not destroy usable data.
17. As a participant with an existing valid local Resolution Set, I want malformed upstream content rejected before replacement, so that a bad upstream publication does not destroy usable data.
18. As a participant, I want the downloaded JSON required to identify the requested Forecast Due Date, so that a wrongly named or mismatched upstream artifact is not installed.
19. As a participant, I want the downloaded JSON required to identify the canonical corresponding Question Set, so that the association between the two round artifacts is trustworthy.
20. As a participant, I want the downloaded JSON required to contain a resolutions collection, so that an unrelated JSON document is not installed as a Resolution Set.
21. As a participant, I want non-standard JSON constants rejected, so that the managed artifact remains portable standard JSON.
22. As a participant, I want unresolved entries accepted, so that progressively updated Resolution Sets remain downloadable before every Forecast has resolved.
23. As a participant, I want resolution rows treated as opaque during download, so that upstream row-schema evolution does not unnecessarily break artifact retrieval.
24. As a participant, I want additional upstream envelope fields tolerated, so that compatible metadata additions do not unnecessarily break artifact retrieval.
25. As a participant, I want to download a Resolution Set without first downloading its Question Set, so that artifact retrieval remains independent and composable.
26. As a participant, I do not want Resolution Set download to trigger an implicit Question Set download, so that one command performs one explicit network operation.
27. As an existing Question Set downloader user, I want Question Set conflict and `ALREADY_PRESENT` behavior to remain unchanged, so that this feature does not alter an established contract.
28. As a toolkit installer, I want the feature to use only the Python standard library, so that the package retains its zero-runtime-dependency property.
29. As a toolkit installer, I want the installed console script to expose the new command, so that wheel installation behaves like source execution.
30. As a library consumer, I want the new function and result type included in the supported public package surface, so that their availability is explicit and testable.
31. As a maintainer, I want Resolution Set policy implemented once behind the public package function, so that the CLI remains a thin adapter and behavior does not diverge.
32. As a maintainer, I want focused tests at the public behavior seam, so that refactoring internal helpers does not require rewriting the feature's contract tests.
33. As a maintainer, I want the README and workspace layout documentation to include Resolution Sets, so that users can discover the feature and understand its managed replacement behavior.

## Implementation Decisions

- Add a public `download_resolution_set` operation that requires a Forecast Due Date and returns a Resolution Set-specific immutable result containing a `DownloadStatus` and canonical filesystem path.
- Export the new operation and result type from the supported package surface alongside the existing Question Set download interface.
- Add `resolution` beneath the existing `download` CLI command. Its `--date` option is required and uses the existing canonical `YYYY-MM-DD` parser.
- The CLI delegates all download policy to the public package operation and retains the existing success output, operational-error output, and exit-code conventions.
- Construct the upstream filename as `<forecast_due_date>_resolution_set.json` and retrieve it directly from ForecastBench's `datasets/resolution_sets` collection.
- Do not enumerate the upstream directory and do not define implicit latest-selection semantics.
- Store the artifact at `.forecastbench/datasets/resolution_sets/<forecast_due_date>_resolution_set.json` relative to the current Forecast Workspace.
- Determine the Forecast Workspace from the current working directory, consistent with the package-function interface established by the existing workspace ADR.
- Download the full response before making the destination visible and translate HTTP, transport, and relevant operating-system failures into the public `ToolkitError`.
- Accept only standard JSON whose top level is an object.
- Require `forecast_due_date` to be a canonical ISO date string and require it to equal the requested Forecast Due Date.
- Require `question_set` to equal `<forecast_due_date>-llm.json`.
- Require `resolutions` to be a list.
- Treat the contents of `resolutions` as opaque during download; unresolved rows, row-level values, and row-level schema are not download validity concerns.
- Permit additional top-level fields so compatible upstream envelope extensions do not require a toolkit release.
- Complete envelope validation before modifying an existing managed Resolution Set.
- Write verified bytes to a temporary file in the destination directory, flush them durably using the existing atomic-write convention, and atomically replace the canonical destination.
- Perform the atomic replacement on every successful call without comparing local and downloaded bytes.
- Return `DownloadStatus.DOWNLOADED` for every successful Resolution Set operation; `ALREADY_PRESENT` remains part of the Question Set contract but is not returned for Resolution Sets.
- Do not require the corresponding Question Set to exist locally and do not download it implicitly.
- Preserve the current Question Set downloader's immutable installation, byte-comparison, conflict, and status behavior.
- Reuse the existing standard-library HTTP and filesystem approach; add no runtime dependency.
- Update user documentation to describe the command, Python operation, workspace location, refresh semantics, outcomes, recovery behavior, public surface, and revised version-one boundaries.
- Keep the existing glossary definition that a Resolution Set is a published, progressively updated record associated with a Question Set.
- Extend the existing implicit-current-workspace package-function decision to cover the new operation rather than introducing a workspace object or override.

## Testing Decisions

- Use the public `download_resolution_set` function as the primary behavioral seam. Tests should observe returned results, requested source identity, managed filesystem state, and public errors rather than call private validation or atomic-write helpers directly.
- Follow the existing Question Set download tests by substituting a fake source at the network boundary and running the public function inside a temporary current Forecast Workspace.
- Verify that a requested Forecast Due Date produces the exact upstream canonical name, canonical managed destination, `DOWNLOADED` status, and expected bytes.
- Verify that an existing destination with different content is atomically replaced by verified upstream content.
- Verify the agreed unconditional-refresh behavior for byte-identical content using filesystem-observable replacement behavior where the supported platform and existing test conventions permit it, without asserting the internal sequence of helper calls.
- Verify that source failures leave an existing managed Resolution Set unchanged and create no destination when none existed.
- Verify that malformed JSON, non-standard JSON, non-object top levels, invalid or mismatched Forecast Due Dates, mismatched Question Set identity, and non-list `resolutions` are rejected before replacement.
- Verify that unresolved resolution rows, arbitrary row contents, and additional top-level fields pass envelope validation.
- Keep CLI tests thin by substituting the public package function and checking required `--date` handling, canonical date parsing, delegation, status-and-path output, operational errors, and exit codes.
- Extend the installed-distribution smoke test to exercise the new console command from an unrelated Forecast Workspace through the existing network stub.
- Extend installed public-surface verification to include the Resolution Set operation and result type while retaining the zero-runtime-dependency assertion.
- Update existing Question Set tests only where shared internal refactoring requires it; their external expectations must remain unchanged.
- A good test for this feature describes public behavior that matters to participants or API consumers and remains valid if the internal source, validation, or atomic-write helpers are reorganized.

## Out of Scope

- Omitting `--date`, selecting a latest Resolution Set, or discovering available rounds.
- Batch download, date ranges, or downloading every Resolution Set.
- Automatically downloading, requiring, or validating against a local Question Set.
- Per-row Resolution Set schema validation or normalization.
- Requiring all resolutions to be complete.
- Scoring Forecast Sets, comparing Forecasts with resolutions, or producing score artifacts.
- Integrating Resolution Sets into Submission Preflight.
- Conditional HTTP requests, ETags, content hashing, or avoiding downloads and writes when content is unchanged.
- Resolution Set-specific `ALREADY_PRESENT`, `UPDATED`, or other cache-status outcomes.
- A force flag, user-selected output path, configurable Forecast Workspace, or workspace override.
- Backups, local edit preservation, version history, or conflict prompts for the managed Resolution Set destination.
- Changes to Question Set download semantics.
- Alternative dataset repositories, authenticated sources, credentials, mirrors, or offline source selection.
- New runtime dependencies.

## Further Notes

- ForecastBench publishes Resolution Sets at https://github.com/forecastingresearch/forecastbench-datasets/tree/main/datasets/resolution_sets.
- Upstream history shows that a dated Resolution Set can be automatically updated repeatedly under the same canonical filename, which is why replacement is the normal operation rather than a conflict.
- Historical and current artifacts share the `forecast_due_date`, `question_set`, and `resolutions` envelope, while unresolved rows are legitimate.
- The feature should remain a simple artifact retrieval operation; future scoring or Resolution Set consumption should be specified separately.
