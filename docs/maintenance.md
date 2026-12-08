# Maintaining the agent setup

This guide covers the maintainer's coding-agent setup: the skills installed from [mattpocock/skills](https://github.com/mattpocock/skills), the pstack plugin, and two gitignored local files: `CLAUDE.local.md` and `.claude/settings.local.json`. Contributors don't need any of it. The skills CLI needs Node.js 22.20 or later.

The skill files live in `.agents/skills/` for Codex, with links in `.claude/skills/` for Claude Code. Git ignores both folders. [skills-lock.json](../skills-lock.json) is the committed record: it pins each skill to an upstream commit and a content hash.

## Set up a machine

Do these steps once per clone, from the repo root. The two files in steps 2 and 3 are gitignored, so a clone doesn't have them.

1. Restore the skills. The CLI fetches the commit recorded for each skill, so you get the files the lock describes:

   ```bash
   npx skills install -a codex -a claude-code
   ```

2. Copy `CLAUDE.local.md` from another clone. Claude Code loads it after `AGENTS.md`. It holds the maintainer's instructions: the pstack writing rules and pointers to `docs/agents/`.

3. Create `.claude/settings.local.json`. It turns on pstack with auto-update and asks before `gh pr merge`:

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

   If the file already exists, merge these keys into it.

4. Start Claude Code and run `/memory`. Check that the list shows `AGENTS.md` and `CLAUDE.local.md`.

## Update the skills

[scripts/update-skills.sh](../scripts/update-skills.sh) wraps `npx skills update`. It also needs `gh`, logged in.

1. Create a branch from `main`.
2. See what changed upstream. This command changes nothing:

   ```bash
   scripts/update-skills.sh --check
   ```

3. Update every skill to upstream `main`, and remove the skills that upstream deleted:

   ```bash
   scripts/update-skills.sh
   ```

4. Review the upstream changes before you commit. Skills run with full agent permissions. Git shows only the `commit` values that changed in `skills-lock.json`, so open the GitHub compare links that the script prints.
5. Commit `skills-lock.json` and open a PR.

Upstream renames a skill by deleting it and adding the new name. For each deleted skill, the script prints the last upstream commit on its folder, which usually names the replacement. The script also lists the upstream skills that are not installed, so you can add the new name. `--check` always shows that list, and an update shows it when it removed a skill.

The script removes a deleted skill only when its files still match the lock. It lists any deleted skill that it kept, which you then remove by hand.

## Add or remove a skill

Install for both agents, so the files land in `.agents/skills/` with links in `.claude/skills/`:

```bash
npx skills add mattpocock/skills -a codex -a claude-code -y -s <name>
npx skills remove -y <name>
```

Commit the changed `skills-lock.json`. If the skill appears in `CLAUDE.local.md`, update that file too.

Then rerun `/setup-matt-pocock-skills` to regenerate `docs/agents/`, and commit what it writes. Tell it to update the `## Agent skills` block in `CLAUDE.local.md`. Its own rule edits `CLAUDE.md`, which is committed.

## pstack

pstack is a Claude Code plugin from the `cursor-plugins` marketplace. `.claude/settings.local.json` turns it on for your sessions in this repo and turns on auto-update for the marketplace (see [Set up a machine](#set-up-a-machine)). A new version loads in the next session. The releases are the commits under [cursor/plugins/pstack](https://github.com/cursor/plugins/commits/main/pstack).

pstack's `/pstack:poteto-mode` runs the `deslop` skill before each commit. That skill is in the `cursor-team-kit` plugin, and the marketplace doesn't offer that plugin to Claude Code. Link the skill from the marketplace clone, once per machine:

```bash
mkdir -p ~/.claude/skills
ln -s ~/.claude/plugins/marketplaces/cursor-plugins/cursor-team-kit/skills/deslop ~/.claude/skills/deslop
```

The link points into the marketplace clone, so the skill updates when the marketplace does.
