# 02 — Document exact-tag GitHub installation and releases

**What to build:** Give toolkit users complete GitHub-only installation and upgrade instructions for both supported uv modes, and give maintainers a concise manual procedure for preparing, publishing, and smoke-testing immutable exact-tag releases.

**Blocked by:** 01 — Add a non-publishing release check.

**Status:** ready-for-agent

- [ ] Participant-facing installation guidance uses the public HTTPS Git source pinned to an exact `vX.Y.Z` tag for both standalone uv tool installation and project dependency installation.
- [ ] The guidance clearly distinguishes an isolated tool installation from a project dependency that supports Python imports and CLI execution in the project environment.
- [ ] Registry-based installation commands are removed from the supported workflow, and the documentation does not claim that the toolkit is published to PyPI.
- [ ] Upgrade guidance requires users to select the next exact version tag; no floating `latest`, stable, major-version, or minor-version ref is documented or created.
- [ ] Shell-path setup remains documented for standalone tool users, and exact local-wheel installation remains available as a distinct source-checkout workflow.
- [ ] Maintainer documentation explains that package versions remain explicit, release tags add the `v` prefix, and the release-check command must pass before tagging.
- [ ] The manual release sequence covers preparing and committing the release state, running the release check, creating and pushing the exact tag, and creating the corresponding GitHub Release with generated notes.
- [ ] The release procedure requires repository-level release immutability before the first release and explains that mistakes are corrected with a new version rather than by retargeting or reusing a published tag.
- [ ] The release procedure creates no attached wheel or source-distribution assets and adds no GitHub Actions or other publication automation.
- [ ] Post-release verification manually smoke-tests standalone CLI installation and project dependency installation from the exact public Git tag in isolated temporary environments.
- [ ] Automated checks remain offline; the normal test and build workflows do not query GitHub or clone the toolkit repository.
- [ ] Development guidance links to the maintainer release procedure and lists the release-check shortcut alongside the existing Make workflows.
- [ ] The first supported release is documented as `v0.1.0`, published manually from the commit containing the release preparation, installation guidance, maintainer procedure, and immutable-release ADR.
- [ ] The documentation remains consistent with the accepted immutable GitHub release decision and follows the repository's single-physical-line prose style.
- [ ] Completing this ticket does not enable GitHub settings, create or push a tag, or publish a GitHub Release; those remain explicit maintainer actions after review and commit.
