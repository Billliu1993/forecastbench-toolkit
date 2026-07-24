# Install Toolkit Releases Directly from GitHub

Status: ready-for-agent

## Problem Statement

ForecastBench participants and Python consumers cannot follow the current installation documentation unless the toolkit is published to a package registry, even though the repository already contains a buildable Python package and an `fbtk` console entry point. The project needs a supported, reproducible way to install releases directly from GitHub, together with a release process that prevents version tags from being silently changed and does not require PyPI.

## Solution

Distribute the toolkit from its public GitHub repository using exact `vX.Y.Z` tags and corresponding immutable GitHub Releases. Support both standalone `fbtk` installation with uv's tool interface and project dependency installation with uv's project interface. Keep the package version explicit, provide a safe local release-check shortcut, document the manual maintainer workflow, and verify the two real GitHub installation paths after each release without introducing live-network dependencies into the automated test suite.

## User Stories

1. As a ForecastBench participant, I want to install `fbtk` directly from GitHub, so that I can use the toolkit without waiting for a PyPI publication.
2. As a ForecastBench participant, I want the installed command available outside the toolkit checkout, so that I can run it from any Forecast Workspace.
3. As a CLI user, I want the installation source pinned to an exact release tag, so that reinstalling the same version retrieves the same source.
4. As a CLI user, I want the installed package to expose the `fbtk` executable, so that direct-from-GitHub installation behaves like an installed wheel.
5. As a CLI user, I want shell-path setup documented, so that I can resolve an installed executable that is not initially on `PATH`.
6. As a Python consumer, I want to add the toolkit directly from an exact GitHub release tag, so that my project can import the supported Python API without using PyPI.
7. As a Python consumer, I want the Git dependency recorded by uv in my project configuration and lockfile, so that collaborators resolve the same toolkit source.
8. As a Python consumer, I want to continue running the CLI through my project environment, so that the dependency and CLI use the same installed release.
9. As a user choosing between installation modes, I want the documentation to distinguish isolated tool installation from project dependency installation, so that I choose the mode that matches whether I need Python imports.
10. As a user, I want registry-only commands removed from the supported instructions, so that I am not directed to a package source the project has chosen not to publish.
11. As a user, I want release examples to name a concrete version such as `v0.1.0`, so that the source of the installation is auditable.
12. As a user, I do not want a floating `latest` tag or moving stable branch presented as a supported source, so that the documented installation remains reproducible.
13. As a user upgrading the standalone tool, I want an explicit command naming the new exact tag, so that changing versions is deliberate.
14. As a project maintainer upgrading a dependency, I want to replace the old exact Git tag with the new one through uv, so that the project lock reflects the selected release.
15. As a user, I want old supported tags to remain valid installation targets, so that historical environments can be recreated.
16. As a maintainer, I want each supported Git tag to have a corresponding GitHub Release, so that supported versions and their release notes are discoverable.
17. As a maintainer, I want GitHub to enforce release immutability, so that a published version tag cannot be moved or silently replaced.
18. As a maintainer, I want a release mistake corrected with a new package version, so that consumers never receive different source under the same supported version.
19. As a maintainer, I want the Git tag's `vX.Y.Z` value to match the package metadata's `X.Y.Z` value, so that source identity and installed distribution identity agree.
20. As a maintainer, I want the package version to remain explicit in project metadata, so that builds do not depend on the presence of Git metadata.
21. As a maintainer, I want release preparation to require an explicit expected version, so that an accidental version mismatch fails visibly.
22. As a maintainer, I want one release-check command to validate the version and run the complete build, so that release preparation follows the repository's established quality pipeline.
23. As a maintainer, I want a missing or mismatched release version rejected before a build begins, so that the failure is fast and actionable.
24. As a maintainer, I want the release-check shortcut to avoid creating or pushing tags, so that validation does not mutate remote repository state.
25. As a maintainer, I want GitHub Release publication to remain an explicit manual action, so that publishing cannot happen accidentally through a local validation command.
26. As a maintainer, I want a concise release guide, so that version validation, building, tagging, publication, and verification happen in the intended order.
27. As a maintainer, I want release-related detail separated from participant usage instructions, so that the README remains focused on installing and using the toolkit.
28. As a maintainer, I want GitHub-generated release notes, so that the initial manual process does not require a separate release-note toolchain.
29. As a maintainer, I do not want to attach built distributions to GitHub Releases, so that direct Git installation remains the single release artifact path under this policy.
30. As a maintainer, I want the normal automated suite to remain independent of GitHub availability, so that local and continuous verification stay deterministic.
31. As a maintainer, I want the existing installed-distribution smoke test reused by release preparation, so that packaging and the console entry point are verified at the highest existing automated seam.
32. As a maintainer, I want both exact-tag GitHub installation modes smoke-tested after publication, so that the public repository, tag, build backend, and uv integration are verified end to end.
33. As a maintainer, I want post-release smoke tests to use temporary isolated environments, so that they do not disturb an existing tool installation or forecasting project.
34. As a maintainer, I want the first supported release to be `v0.1.0`, so that it matches the package's current explicit version.
35. As a maintainer, I want `v0.1.0` to point to the commit containing the installation documentation, release guide, release check, and release-policy ADR, so that the first supported release documents its own lifecycle.
36. As a future maintainer, I want the reason for immutable releases recorded, so that inability to retarget a published version is recognized as deliberate policy rather than a GitHub limitation to work around.

## Implementation Decisions

- GitHub is the only supported remote distribution source for this work. Do not publish the toolkit to PyPI or document registry-based installation commands.
- Support two GitHub installation modes: an isolated uv-managed CLI tool and a Git dependency added to another Python project.
- Both modes must use the public repository's HTTPS Git URL with an exact `vX.Y.Z` ref.
- Preserve the existing distinction between standalone tool installation, which exposes `fbtk` without making the package importable in unrelated environments, and project dependency installation, which supports both Python imports and the CLI in that project environment.
- Use exact release tags only. Do not create or document a floating `latest` tag, a moving major-version tag, or a moving stable branch.
- Upgrades explicitly name the next exact tag. Reinstalling the standalone tool with the new Git source replaces the prior source constraint; project consumers update their Git dependency and lock through uv.
- Keep the package version explicit in project metadata. A Git tag includes the `v` prefix, while the installed package version does not.
- Add a public maintainer shortcut named `release-check` that requires a `RELEASE_VERSION` argument.
- The release check must fail before building when the argument is absent or differs from the explicit package version.
- A successful release check delegates to the existing build target so that the established `build → test → check` chain remains the single quality pipeline.
- The release check is local and non-publishing. It must not change versions, create tags, push Git refs, change repository settings, create GitHub Releases, or upload artifacts.
- Keep release publication manual for now; do not add GitHub Actions or another release automation system.
- Document the manual sequence: prepare and commit the release state, run the release check, create an exact version tag, push that tag, create a corresponding GitHub Release with generated notes, and perform post-release smoke tests.
- Enable GitHub's repository-level immutable-releases setting before publishing the first release. Once published, corrections use a new version rather than moving or reusing a supported tag.
- Create one GitHub Release for every supported exact version tag. Do not create a GitHub Release for any floating ref.
- Do not attach wheels or source distributions to GitHub Releases. GitHub's generated source archives may exist, but uv installs from the tagged Git repository.
- Update participant-facing installation documentation to use the exact GitHub tag for both supported uv modes, explain their isolation difference, and document explicit upgrades.
- Retain exact local-wheel installation instructions as a source-checkout workflow, clearly separate from supported GitHub release installation.
- Add a maintainer-focused release guide and link it from the development documentation.
- The first supported release is `v0.1.0`, created only after the release-preparation changes are committed.
- Preserve the existing package layout, build backend, console entry point, supported Python API, Python requirement, zero-runtime-dependency property, and CLI behavior; direct GitHub installation requires no runtime feature change.
- Follow the accepted immutable-release ADR, which records the trade-off between supply-chain integrity and the inability to retarget a mistaken published version.

## Testing Decisions

- Use the `make release-check RELEASE_VERSION=…` process boundary as the single automated release-preparation seam. Tests and verification should observe its exit status and whether it reaches the established build pipeline rather than test Makefile implementation details.
- Verify that omitting `RELEASE_VERSION` exits nonzero before the build starts and reports an actionable requirement.
- Verify that a version differing from the explicit package version exits nonzero before the build starts and identifies the mismatch.
- Verify that the matching current version reaches and completes the existing build target.
- Reuse the existing installed-distribution test as prior art and coverage for the built wheel, installed package metadata, zero runtime dependencies, public Python surface, executable entry point, and operation from an unrelated Forecast Workspace.
- Do not introduce a lower-level release-version helper seam unless the Make target cannot remain clear without one.
- Keep all automated tests offline. Do not make routine checks, tests, or builds clone the toolkit from GitHub or query GitHub Releases.
- After publishing a release, manually install the standalone CLI from the exact tag in an isolated temporary uv tool directory, verify the installed package version, and invoke `fbtk --help`.
- After publishing a release, manually create a temporary Python project, add the toolkit from the same exact tag, verify that the supported package can be imported, and invoke the CLI through the project environment.
- The post-release smoke tests should exercise the public Git URL and exact tag rather than a local checkout, local wheel, default branch, or cached preexisting installation.
- A good test for this work validates behavior meaningful to installers or maintainers—version agreement, complete build success, installed distribution behavior, or exact-tag installation—and remains valid if the Makefile's internal shell expressions or documentation structure change.

## Out of Scope

- Publishing the toolkit to PyPI or any other Python package registry.
- Registry-based `uv add`, `uv tool install`, pip, pipx, or installer support beyond the two agreed GitHub-backed uv modes.
- A floating `latest`, `stable`, major-version, or minor-version Git ref.
- Automatic discovery of newer toolkit releases from an installation pinned to an exact tag.
- Deriving the package version from Git tags or adding a VCS-versioning build plugin.
- Automatically changing the package version.
- A Make target or script that creates tags, pushes refs, changes GitHub settings, publishes Releases, or uploads assets.
- GitHub Actions, scheduled jobs, release bots, or automatic release publication.
- Attached wheels, source distributions, checksums, signatures, or custom provenance artifacts on GitHub Releases.
- A tag-signing or commit-signing policy.
- Private-repository authentication or credential-management guidance.
- Changes to the toolkit's runtime commands, Python API, Forecast Workspace behavior, validation policy, download behavior, or runtime dependencies.
- Live GitHub access in the automated test suite.
- Publishing `v0.1.0` as an unattended implementation action; publication remains the documented manual maintainer step after the repository changes are reviewed and committed.
- A permanent commitment never to use PyPI. Registry distribution can be proposed separately in the future, but it is not part of this release path.

## Further Notes

- The current repository already has standards-based package metadata, a build backend, an `fbtk` console entry point, and an installed-wheel smoke test.
- An isolated uv installation from the current exact GitHub commit was successfully verified during discovery, confirming that no toolkit runtime change is needed for Git-ref installation.
- At discovery time, the public repository's `main` branch matched the local commit and the repository had no tags or GitHub Releases.
- GitHub Release objects are based on Git tags but are not technically required by uv; they are included for discoverability, generated notes, and enforced immutability.
- GitHub's “Latest” release designation is not a Git ref and is intentionally not used as an installation source.
- The release-policy ADR was created during design because immutable release enforcement is consequential, surprising without context, and intentionally trades correction-by-retagging for source integrity.
