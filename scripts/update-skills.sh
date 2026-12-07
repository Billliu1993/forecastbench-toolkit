#!/usr/bin/env bash
# Updates the skills installed from mattpocock/skills to upstream main, removes
# the ones upstream deleted, and reports what changed. Upstream renames a skill
# by deleting it and adding the new name, so a renamed skill shows up as removed
# here and its new name as available.
#
#   scripts/update-skills.sh           update and prune, then report
#   scripts/update-skills.sh --check   report what changed upstream; change nothing
#
# Run it on a branch, then review the upstream changes, commit skills-lock.json,
# and open a PR. Needs git, gh (logged in), node and npx.
set -euo pipefail

SOURCE=mattpocock/skills
LOCK=skills-lock.json
AGENTS=(-a codex -a claude-code)

mode=${1:-update}
case $mode in
  update | --check) ;;
  *) echo "usage: scripts/update-skills.sh [--check]" >&2; exit 2 ;;
esac

cd "$(git rev-parse --show-toplevel)"
for cmd in git gh node npx; do
  command -v "$cmd" >/dev/null 2>&1 || { echo "missing: $cmd" >&2; exit 1; }
done
gh auth status >/dev/null 2>&1 || { echo "gh is not logged in: run gh auth login" >&2; exit 1; }

# locked: names of the skills this repo installed from SOURCE.
locked() {
  node -e '
    const lock = require(process.argv[1]);
    for (const [name, skill] of Object.entries(lock.skills || {}))
      if (skill.source === process.argv[2]) console.log(name);
  ' "$PWD/$LOCK" "$SOURCE" | sort -u
}

# commits: the upstream commits the locked skills from SOURCE are pinned to.
commits() {
  node -e '
    const lock = require(process.argv[1]);
    for (const skill of Object.values(lock.skills || {}))
      if (skill.source === process.argv[2] && skill.commit) console.log(skill.commit);
  ' "$PWD/$LOCK" "$SOURCE" | sort -u
}

# skill_path NAME: the folder the skill was installed from upstream.
skill_path() {
  node -e 'console.log(require(process.argv[1]).skills[process.argv[2]].skillPath.replace(/\/SKILL\.md$/, ""))' \
    "$PWD/$LOCK" "$1"
}

# upstream: names of the skill folders upstream. A truncated tree would make
# skills look deleted, so stop instead.
upstream() {
  local names
  names=$(gh api "repos/$SOURCE/git/trees/HEAD?recursive=1" \
    --jq 'if .truncated then "TRUNCATED" else (.tree[].path | select(test("^skills/.+/SKILL\\.md$")) | split("/")[-2]) end')
  if [[ $names == *TRUNCATED* ]]; then
    echo "GitHub truncated the $SOURCE tree, so deleted skills can't be told apart" >&2
    exit 1
  fi
  printf '%s\n' "$names" | sort -u
}

upstream_list=$(mktemp)
trap 'rm -f "$upstream_list"' EXIT
upstream > "$upstream_list"
gone=$(comm -23 <(locked) "$upstream_list")
new=$(comm -13 <(locked) "$upstream_list")

report() {
  if [[ -n $gone ]]; then
    echo "Deleted upstream (still installed here):"
    while read -r name; do
      echo "  - $name ($(skill_path "$name"))"
      gh api "repos/$SOURCE/commits?path=$(skill_path "$name")&per_page=1" \
        --jq '.[0] | "      last upstream commit: \(.sha[:7]) \(.commit.author.date[:10]) \(.commit.message | split("\n")[0])"' \
        2>/dev/null || true
    done <<< "$gone"
  else
    echo "Deleted upstream: none"
  fi
  if [[ -n $new && ( -n $gone || $mode == --check ) ]]; then
    echo "Available upstream, not installed (add one with: npx skills@latest add $SOURCE ${AGENTS[*]} -y -s <name>):"
    printf '%s\n' "$new" | paste -sd, - | sed 's/,/, /g; s/^/  /'
  fi
}

if [[ $mode == --check ]]; then
  report
  echo
  npx -y skills@latest check
  exit 0
fi

branch=$(git branch --show-current)
if [[ -z $branch || $branch == main ]]; then
  echo "Run this on a branch, not on main." >&2
  exit 1
fi
if [[ -n $(git status --porcelain -- "$LOCK") ]]; then
  echo "$LOCK has uncommitted changes. Commit or discard them first." >&2
  exit 1
fi

report
old_commits=$(commits)
echo "Updating to upstream main and pruning deleted skills"
npx -y skills@latest update -p -y --prune

kept=$(comm -12 <(locked) <(printf '%s\n' "$gone" | sed '/^$/d'))
if [[ -n $kept ]]; then
  echo
  echo "Kept by --prune because they are modified or can't be verified (remove with: npx skills@latest remove -y <name>):"
  printf '%s\n' "$kept" | sed 's/^/  - /'
fi

echo
if [[ -z $(git status --porcelain -- "$LOCK") ]]; then
  echo "No changes: everything is up to date."
  exit 0
fi
new_commit=$(gh api "repos/$SOURCE/commits/HEAD" --jq .sha)
echo "Review the upstream changes before you commit (skills run with full agent permissions):"
while read -r old; do
  if [[ -n $old && $old != "$new_commit" ]]; then
    echo "  https://github.com/$SOURCE/compare/$old...$new_commit"
  fi
done <<< "$old_commits"
echo "Then commit $LOCK and open a PR."
