## Project Basics

- Python version: 3.12 or newer.
- Use `uv` for environment and dependency management.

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

## Git and pull requests

- **Ask first** before changing `main` on the remote, whatever a skill says: pushing to it, merging a PR into it, or rewriting its history. Work freely on your own branches, including force-pushes and opening PRs.
- **PR bodies**: write them with the `pr` skill.

## Writing

- **Text for people**, however short, such as docs, READMEs, PR bodies, commit messages, and issues: before you write or review it, read the `pstack:technical-writing` skill, and before you finish, read the `pstack:unslop` skill.
- **Text for agents**, such as skills, `AGENTS.md`, and `CLAUDE.md`: use the `writing-for-agents` skill instead.
- Write each prose paragraph or list item on a single physical line; do not hard-wrap sentences to a fixed column.
- Keep structural line breaks for headings, lists, tables, and fenced code blocks.

## Agent skills

Skills from `mattpocock/skills` live in the gitignored `.agents/skills/` and `.claude/skills/`, pinned by `skills-lock.json`. When a skill named here is missing, restore them with `npx skills install -a codex -a claude-code`. To add, remove, or update a skill, follow `docs/maintenance.md`.

### Issue tracker

GitHub Issues in `Billliu1993/forecastbench-toolkit`. See `docs/agents/issue-tracker.md`.

### Triage labels

The 5 default triage labels. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
