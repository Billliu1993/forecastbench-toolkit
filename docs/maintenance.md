# Maintaining the agent setup

The maintainer's coding-agent setup is the skills from [mattpocock/skills](https://github.com/mattpocock/skills), the pstack plugin, and two gitignored files: `CLAUDE.local.md` and `.claude/settings.local.json`. Contributors don't need any of it.

The skills live in the gitignored `.agents/skills/` and `.claude/skills/`. [skills-lock.json](../skills-lock.json) pins each skill to an upstream commit. The skills CLI needs Node.js 22.20 or later.

## Set up a clone

Run these steps from the repo root.

1. Restore the skills from the lock file:

   ```bash
   npx skills install -a codex -a claude-code
   ```

2. Copy `CLAUDE.local.md` from another clone.

3. Create `.claude/settings.local.json`. It turns on pstack with auto-update and asks before `gh pr merge`. If the file exists, merge these keys into it:

   ```json
   {
     "permissions": {
       "ask": ["Bash(gh pr merge *)"]
     },
     "enabledPlugins": {
       "pstack@cursor-plugins": true
     },
     "extraKnownMarketplaces": {
       "cursor-plugins": {
         "source": { "source": "github", "repo": "cursor/plugins" },
         "autoUpdate": true
       }
     }
   }
   ```

4. Once per machine, link the `deslop` skill that `/pstack:poteto-mode` runs before each commit. The marketplace doesn't offer its plugin, `cursor-team-kit`, to Claude Code:

   ```bash
   mkdir -p ~/.claude/skills
   ln -s ~/.claude/plugins/marketplaces/cursor-plugins/cursor-team-kit/skills/deslop ~/.claude/skills/deslop
   ```

5. Start Claude Code and run `/memory`. Check that it lists `AGENTS.md` and `CLAUDE.local.md`.

## Update the skills

[scripts/update-skills.sh](../scripts/update-skills.sh) wraps `npx skills update` and needs `gh`, logged in. Work on a branch from `main`.

1. See what changed upstream. This command changes nothing:

   ```bash
   scripts/update-skills.sh --check
   ```

2. Update every skill to upstream `main`:

   ```bash
   scripts/update-skills.sh
   ```

3. Open the compare links that the script prints, and review the changes. Skills run with full agent permissions.
4. Commit `skills-lock.json` and open a PR.

Upstream renames a skill by deleting it and adding the new name. For a deleted skill, the script prints its last upstream commit, which usually names the replacement.

## Add or remove a skill

```bash
npx skills add mattpocock/skills -a codex -a claude-code -y -s <name>
npx skills remove -y <name>
```

Then rerun `/setup-matt-pocock-skills` to regenerate `docs/agents/`. Tell it to write its `## Agent skills` block in `CLAUDE.local.md`, because its own rule edits the committed `CLAUDE.md`. Commit `skills-lock.json` and the files the rerun writes.
