#!/usr/bin/env bash
# Install project skill symlinks for Cursor / Claude Code / Codex.
# Run from the repo root:
#   bash agent-skills/install-skills.sh
# Host skill paths are local (gitignored). Fail loud on unknown hosts / missing SKILL.md.

set -euo pipefail

HOSTS=("cursor" "claude" "codex")
if [[ $# -gt 0 ]]; then
  HOSTS=("$@")
fi

SKILLS=(behavior-interview behavior-measure behavior-report)
declare -A HOST_ROOTS=(
  [cursor]=".cursor/skills"
  [claude]=".claude/skills"
  [codex]=".agents/skills"
)

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$REPO_ROOT"

for h in "${HOSTS[@]}"; do
  key="$(printf '%s' "$h" | tr '[:upper:]' '[:lower:]')"
  if [[ -z "${HOST_ROOTS[$key]+x}" ]]; then
    echo "Unknown host '$h'. Documented hosts: cursor, claude, codex. See agent-skills/INSTALL.md — do not invent a path." >&2
    exit 1
  fi
done

for h in "${HOSTS[@]}"; do
  key="$(printf '%s' "$h" | tr '[:upper:]' '[:lower:]')"
  root="${HOST_ROOTS[$key]}"
  mkdir -p "$root"
  for s in "${SKILLS[@]}"; do
    src="$REPO_ROOT/agent-skills/$s"
    dest="$REPO_ROOT/$root/$s"
    if [[ ! -d "$src" ]]; then
      echo "Missing skill folder: $src" >&2
      exit 1
    fi
    if [[ -e "$dest" ]]; then
      echo "refusing to overwrite $dest" >&2
      exit 1
    fi
    ln -s "../../agent-skills/$s" "$dest"
    if [[ ! -f "$dest/SKILL.md" ]]; then
      echo "After install, missing SKILL.md at $dest/SKILL.md (discovery would silently skip)" >&2
      exit 1
    fi
    echo "OK $key -> $dest -> $(readlink "$dest")"
  done
done

echo "Installed hosts: ${HOSTS[*]}. Paths under .cursor/skills, .claude/skills, .agents/skills are local — not committed."
