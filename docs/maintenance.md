# Maintaining the agent setup

The maintainer's coding-agent setup is a personal plugin of skills from [mattpocock/skills](https://github.com/mattpocock/skills) installed at user scope, the pstack plugin, and two gitignored files: `CLAUDE.local.md` and `.claude/settings.local.json`. Contributors don't need any of it.

## Set up a clone

Run these steps from the repo root.

1. Copy `CLAUDE.local.md` from another clone.

2. Create `.claude/settings.local.json`. It turns on pstack with auto-update and asks before `gh pr merge`. If the file exists, merge these keys into it:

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

3. Once per machine, link the `deslop` skill that `/pstack:poteto-mode` runs before each commit. The marketplace doesn't offer its plugin, `cursor-team-kit`, to Claude Code:

   ```bash
   mkdir -p ~/.claude/skills
   ln -s ~/.claude/plugins/marketplaces/cursor-plugins/cursor-team-kit/skills/deslop ~/.claude/skills/deslop
   ```

4. Start Claude Code and run `/memory`. Check that it lists `AGENTS.md` and `CLAUDE.local.md`.

## Work in a worktree

A worktree gets only tracked files. Claude Code finds the rest of the setup in most worktrees:

- The skills load in every worktree, because the plugin is installed at user scope.
- Claude Code reads `.claude/settings.local.json` from the main checkout.
- In a worktree under `.claude/worktrees/`, such as one from `claude -w`, Claude Code loads the main checkout's `CLAUDE.local.md`. Don't copy the file into these worktrees with `.worktreeinclude`. A copy loads a second time.

A worktree outside `.claude/worktrees/`, such as one from `git worktree add ../<name>`, doesn't load `CLAUDE.local.md`. Run this command in the root of that worktree to link the file:

```bash
ln -s "$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")/CLAUDE.local.md" .
```

## Regenerate docs/agents

After you add or remove a skill in the plugin, rerun `/setup-matt-pocock-skills` to regenerate `docs/agents/`. Tell it to write its `## Agent skills` block in `CLAUDE.local.md`, because its own rule edits the committed `CLAUDE.md`. Commit the files that the rerun writes.
