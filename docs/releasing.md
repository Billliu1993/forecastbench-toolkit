# Releasing ForecastBench Toolkit

This is the manual maintainer procedure for publishing supported toolkit versions from GitHub. GitHub is the supported remote distribution source for this procedure; release publication is not automated and does not publish to a package registry.

## Release policy

- Every supported version has an exact `vX.Y.Z` Git tag and a corresponding published GitHub Release.
- The package version remains explicit as `X.Y.Z` in `pyproject.toml`; the Git tag adds the `v` prefix.
- Supported installation instructions always name an exact version tag. Do not create or document moving `latest`, stable, major-version, or minor-version Git refs.
- Keep every supported version tag available so historical installations remain reproducible.
- Enable repository-level release immutability before publishing the first Release. Published mistakes are corrected with a new package version and tag, never by moving or reusing an existing supported tag.
- Use GitHub-generated release notes. Do not attach the locally built wheel or source distribution to the GitHub Release; GitHub's automatic source archives may remain.
- Keep publication manual. This procedure does not add GitHub Actions, release bots, or another automated publisher.

GitHub may mark one Release as “Latest,” but that designation is not a Git ref and is never an installation target.

## Prepare the release commit

1. Choose the package version and matching tag, such as package version `0.1.0` and tag `v0.1.0`.
2. Set the selected package version with uv, replacing the example with the version being prepared:

```console
uv version 0.1.0
```

The command updates both the explicit `[project].version` in `pyproject.toml` and the root package entry in `uv.lock`. If `pyproject.toml` is edited manually instead, run `uv lock` immediately afterward; the release commit must include both files with the same package version.

3. Find every remaining reference to the previous version. For example, after you move from `0.1.0` to the next version, run:

```console
git grep -nF '0.1.0'
```

Step 2 already changed `pyproject.toml` and `uv.lock`, so they no longer match. Update the hits that name the supported release:

- The install commands and wheel file names in `README.md`.
- The two "To upgrade" examples in `README.md`. Set them to the version after the new one, so they show an upgrade.
- The version expectations in `tests/`.

Keep the other hits. The sentences about the first release, `v0.1.0`, in `docs/releasing.md` describe history. The other commands and checks in `docs/releasing.md`, and the usage message in `Makefile`, use `0.1.0` as an example version.

4. Complete and review the release state, then commit the updated metadata, lockfile, tests, and documentation through the normal branch workflow before creating a tag.
5. From that committed state, run the complete release check with the package version without the `v` prefix:

```console
make release-check RELEASE_VERSION=0.1.0
```

The release check must finish successfully before tagging. It verifies the explicit version and delegates to the established build, test, lint, format, type-check, and installed-distribution coverage; it does not change versions, create or push tags, change GitHub settings, publish a Release, or upload artifacts.

If any correction changes the release commit, commit the correction and rerun the release check before tagging.

The first supported release is `v0.1.0`. Its tag must point to the reviewed commit containing the release check, exact-tag installation guidance, this maintainer procedure, and [the immutable-release ADR](adr/0003-publish-immutable-github-releases.md).

## Enable release immutability

Before publishing the first GitHub Release, open the repository on GitHub, go to **Settings**, scroll to **Releases**, and select **Enable release immutability**. The setting protects only Releases published after it is enabled, so confirm it before continuing with `v0.1.0`.

Release immutability prevents the tag associated with a published Release from being modified or deleted. A draft remains mutable until publication, so this project treats the published Release as the point after which the version can only be corrected by issuing a new version.

## Tag and publish

Create the exact tag on the reviewed release commit, inspect it, and push that tag:

```console
git tag -a v0.1.0 -m "ForecastBench Toolkit v0.1.0"
git show --no-patch v0.1.0
git push origin v0.1.0
```

Create the corresponding GitHub Release from the already-pushed tag and ask GitHub to generate its title and notes:

```console
gh release create v0.1.0 --verify-tag --generate-notes
```

Do not pass wheel, source-distribution, or other asset paths to `gh release create`. Publish exactly one GitHub Release for the exact supported tag.

## Smoke-test the published tag

These are manual post-release checks because they intentionally access the public GitHub repository. Routine `make check`, `make test`, `make build`, and `make release-check` runs stay offline with respect to GitHub and must not clone this repository or query its Releases.

### Standalone CLI installation

Create isolated uv tool, executable, and cache directories, then install from the exact public tag:

```console
tool_smoke_root="$(mktemp -d)"
UV_TOOL_DIR="$tool_smoke_root/tools" UV_TOOL_BIN_DIR="$tool_smoke_root/bin" UV_CACHE_DIR="$tool_smoke_root/cache" uv tool install 'git+https://github.com/Billliu1993/forecastbench-toolkit.git@v0.1.0'
UV_TOOL_DIR="$tool_smoke_root/tools" UV_TOOL_BIN_DIR="$tool_smoke_root/bin" UV_CACHE_DIR="$tool_smoke_root/cache" uv tool list
"$tool_smoke_root/bin/fbtk" --help
```

Confirm that `uv tool list` reports `forecastbench-toolkit v0.1.0`, that it exposes `fbtk`, and that `fbtk --help` succeeds. The temporary directories prevent the check from replacing an existing tool installation or reusing its cache.

### Project dependency installation

Create a separate temporary project and cache, add the same exact public tag, verify the import and installed package version, and invoke the project-local CLI:

```console
project_smoke_root="$(mktemp -d)"
cd "$project_smoke_root"
UV_CACHE_DIR="$project_smoke_root/cache" uv init --bare --python 3.12
UV_CACHE_DIR="$project_smoke_root/cache" uv add 'git+https://github.com/Billliu1993/forecastbench-toolkit.git@v0.1.0'
UV_CACHE_DIR="$project_smoke_root/cache" uv run python -c 'import importlib.metadata as metadata; import forecastbench_toolkit; print(metadata.version("forecastbench-toolkit"))'
UV_CACHE_DIR="$project_smoke_root/cache" uv run fbtk --help
```

Confirm that the Python command prints `0.1.0`, the import succeeds, `fbtk --help` succeeds, and uv records the Git dependency and exact resolved commit in the temporary project's `pyproject.toml` and `uv.lock`.

After both checks pass, return to the original working directory and remove the temporary directories when they are no longer needed. If either check fails, do not move or recreate the published tag; diagnose the release and publish any required correction as a new version.
