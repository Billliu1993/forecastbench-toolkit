# Maintainer agent instructions

The maintainer's personal agent workflow for this repo. Claude Code loads this file only through the maintainer's gitignored `CLAUDE.local.md`, which contains `@docs/agents/maintainer.md`. It relies on tools outside the repo: the pstack plugin and the skills pinned in `skills-lock.json`.

## Pull requests

- **PR bodies**: write them with the `pr` skill.

## Writing

- **Text for people**, however short, such as docs, READMEs, PR bodies, commit messages, and issues: before you write or review it, read the `pstack:technical-writing` skill, and before you finish, read the `pstack:unslop` skill.
- **Text for agents**, such as skills, `AGENTS.md`, `CLAUDE.md`, and this file: use the `writing-for-agents` skill instead.

## Agent skills

Skills from `mattpocock/skills` live in the gitignored `.agents/skills/` and `.claude/skills/`, pinned by `skills-lock.json`. When a skill named here is missing, restore them with `npx skills install -a codex -a claude-code`. To add, remove, or update a skill, follow `docs/maintenance.md`.

### Issue tracker

GitHub Issues in `Billliu1993/forecastbench-toolkit`. See `docs/agents/issue-tracker.md`.

### Triage labels

The 5 default triage labels. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
