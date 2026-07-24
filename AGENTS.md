## Project Basics

- Python version: 3.12 or newer.
- Use `uv` for environment and dependency management.
- Keep project runtime, development, test, fixture-generation, and documentation toolchains Python-only.

## Working Style

- Prefer simple, local changes over broad refactors.
- Do not add dependencies unless they are clearly needed.
- Format commit messages according to [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/) using `<type>[optional scope]: <description>`.
- Update this file as real conventions, commands, or test workflows emerge.

## Common Commands

- `make check` runs Ruff linting, Ruff format verification, and `ty` type checking.
- `make fix` applies safe Ruff fixes and formatting, then runs `make check`.
- `make test` runs `make check` before the full pytest suite.
- `make build` runs `make test` before building the source distribution and wheel.
- `make release-check RELEASE_VERSION=<version>` requires an exact package-version match before delegating to `make build`; it does not publish or change release state.

## Documentation Style

- Write each prose paragraph or list item on a single physical line; do not hard-wrap sentences to a fixed column.
- Keep structural line breaks for headings, lists, tables, and fenced code blocks.

## Agent skills

### Issue tracker

Issues are tracked as local Markdown files under `.scratch/<feature>/`. See `docs/agents/issue-tracker.md`.

### Triage labels

Triage states use the five default canonical role strings. See `docs/agents/triage-labels.md`.

### Domain docs

Domain documentation uses the single-context layout. See `docs/agents/domain.md`.
