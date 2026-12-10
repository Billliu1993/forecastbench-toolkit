# AGENTS.md

ForecastBench Toolkit is a Python package and the `fbtk` CLI. It downloads Question Sets and Resolution Sets, and runs Submission Preflight on a Forecast Set.

## Project Basics

- Python version: 3.12 or newer.
- Use `uv` for environment and dependency management.
- Run `make test` before you commit: it runs Ruff, the Ruff format check, `ty`, and pytest. `make fix` applies safe Ruff fixes. The `Makefile` has the other targets.
- The tests stub the network. To verify a change end to end, or before a release, follow `.claude/skills/verify-fbtk/SKILL.md`. It drives the installed `fbtk` against live ForecastBench data.

## Git and pull requests

- **Ask first** before changing `main` on the remote, whatever a skill says: pushing to it, merging a PR into it, or rewriting its history. Work freely on your own branches, including force-pushes and opening PRs.
- **Commit messages**: follow [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/): `<type>[optional scope]: <description>`.

## Domain

- `GLOSSARY.md` defines the domain terms, such as Question Set, Forecast Set, and Submission Preflight. Use those terms in code, tests, docs, and issues.
- `docs/adr/` records the design decisions. Read the ADRs that touch the area you change.
