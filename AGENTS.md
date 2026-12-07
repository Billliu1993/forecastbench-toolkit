# AGENTS.md

ForecastBench Toolkit is a Python package and the `fbtk` CLI. It downloads Question Sets and Resolution Sets, and runs Submission Preflight on a Forecast Set.

## Project Basics

- Python version: 3.12 or newer.
- Use `uv` for environment and dependency management.
- Run `make test` before you commit: it runs Ruff, the Ruff format check, `ty`, and pytest. `make fix` applies safe Ruff fixes. The `Makefile` has the other targets.

## Git and pull requests

- **Ask first** before changing `main` on the remote, whatever a skill says: pushing to it, merging a PR into it, or rewriting its history. Work freely on your own branches, including force-pushes and opening PRs.
- **PR bodies**: write them with the `pr` skill.
- **Commit messages**: follow [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/): `<type>[optional scope]: <description>`.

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
