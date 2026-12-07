# Maintaining the agent setup

This guide covers the agent skills installed from [mattpocock/skills](https://github.com/mattpocock/skills) and the pstack plugin. The skills CLI needs Node.js 22.20 or later.

The skill files live in `.agents/skills/` for Codex, with links in `.claude/skills/` for Claude Code. Git ignores both folders. [skills-lock.json](../skills-lock.json) is the committed record: it pins each skill to an upstream commit and a content hash.

## Restore the skills after a clone

Run this from the repo root:

```bash
npx skills install -a codex -a claude-code
```

The CLI fetches the commit recorded for each skill, so you get the same files as the lock describes.

## Update the skills

1. Create a branch from `main`.
2. See what changed upstream. This command changes nothing:

   ```bash
   npx skills check
   ```

3. Update every skill to upstream `main`, and remove the skills that upstream deleted:

   ```bash
   npx skills update -p -y --prune
   ```

4. Review the upstream changes before you commit. Skills run with full agent permissions. Git shows only the `commit` values that changed in `skills-lock.json`, so compare them on GitHub at `https://github.com/mattpocock/skills/compare/<old-commit>...<new-commit>`.
5. Commit `skills-lock.json` and open a PR.

Upstream renames a skill by deleting it and adding the new name. After `--prune` removes a skill, list the skills upstream has and add the new name if you want it:

```bash
npx skills add mattpocock/skills --list
```

## Add or remove a skill

Install for both agents, so the files land in `.agents/skills/` with links in `.claude/skills/`:

```bash
npx skills add mattpocock/skills -a codex -a claude-code -y -s <name>
npx skills remove -y <name>
```

Commit the changed `skills-lock.json`. If the skill appears in [AGENTS.md](../AGENTS.md), update that file in the same commit.

## pstack

pstack is a Claude Code plugin from the `cursor-plugins` marketplace. [.claude/settings.json](../.claude/settings.json) turns it on for sessions in this repo and turns on auto-update for the marketplace. A new version loads in the next session. The releases are the commits under [cursor/plugins/pstack](https://github.com/cursor/plugins/commits/main/pstack).
