#!/usr/bin/env bash
# Link rules/AGENTS.md and core skills/* to local AI coding agents (idempotent).
# Works on macOS (BSD) and Linux (GNU).
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
RULES_SRC="$REPO_DIR/rules/AGENTS.md"
SKILLS_SRC="$REPO_DIR/skills"
PI_AGENT_DIR="${PI_CODING_AGENT_DIR:-$HOME/.pi/agent}"

link_rule() {
  local dst=$1
  local force_dir=${2:-0}
  local parent
  parent="$(dirname "$dst")"

  if [ ! -d "$parent" ]; then
    if [ "$force_dir" = "1" ]; then
      mkdir -p "$parent"
    else
      return 0
    fi
  fi

  if [ -L "$dst" ] && [ "$(readlink "$dst")" = "$RULES_SRC" ]; then
    echo "Rule already linked: $dst"
    return 0
  fi

  if [ -e "$dst" ] || [ -L "$dst" ]; then
    mv "$dst" "$dst.bak-$(date +%Y%m%d%H%M%S)"
  fi

  ln -s "$RULES_SRC" "$dst"
  echo "Linked rule: $dst -> $RULES_SRC"
}

link_skill() {
  local dst_dir=$1
  local name=$2
  local target="$SKILLS_SRC/$name"

  [ -f "$target/SKILL.md" ] || return 0

  if [ -L "$dst_dir/$name" ]; then
    if [ "$(readlink "$dst_dir/$name")" = "$target" ]; then
      return 0
    fi
    rm "$dst_dir/$name"
  elif [ -e "$dst_dir/$name" ]; then
    echo "Skipped existing non-symlink skill dir: $dst_dir/$name"
    return 0
  fi

  ln -s "$target" "$dst_dir/$name"
  echo "Linked skill: $dst_dir/$name -> $target"
}

clean_skill_dir() {
  local dst_dir=$1
  [ -d "$dst_dir" ] || return 0
  for link in "$dst_dir"/*; do
    [ -L "$link" ] || continue
    case "$(readlink "$link")" in
      "$SKILLS_SRC"/*)
        if [ ! -e "$link" ] || [ ! -f "$link/SKILL.md" ]; then
          rm "$link"
          echo "Removed dead skill link: $link"
        fi
        ;;
    esac
  done
}

sync_skills_dir() {
  local dst_dir=$1
  mkdir -p "$dst_dir"
  for src in "$SKILLS_SRC"/*/; do
    [ -d "$src" ] || continue
    link_skill "$dst_dir" "$(basename "${src%/}")"
  done
  clean_skill_dir "$dst_dir"
}

# 1. Global rules symlinks
link_rule "$HOME/.claude/CLAUDE.md" 1
link_rule "${XDG_CONFIG_HOME:-$HOME/.config}/devin/AGENTS.md" 0
link_rule "${CODEX_HOME:-$HOME/.codex}/AGENTS.md" 0
link_rule "$PI_AGENT_DIR/AGENTS.md" 0
link_rule "$HOME/.qoder/AGENTS.md" 0
link_rule "$HOME/.zcode/AGENTS.md" 0
link_rule "$HOME/.gemini/GEMINI.md" 0
link_rule "$HOME/.copilot/copilot-instructions.md" 0

# 2. Core skills symlinks (always ensure ~/.agents/skills, ~/.claude/skills, and $PI_AGENT_DIR/skills)
sync_skills_dir "$HOME/.agents/skills"
sync_skills_dir "$HOME/.claude/skills"
sync_skills_dir "$PI_AGENT_DIR/skills"

# Sync to other installed agent skill directories when their config root exists
for root_and_sub in \
  "$HOME/.grok:skills" \
  "${XDG_CONFIG_HOME:-$HOME/.config}/devin:skills" \
  "$HOME/.qoder:skills" \
  "$HOME/.gemini:config/skills" \
  "$HOME/.zcode:skills" \
  "${CODEX_HOME:-$HOME/.codex}:skills"; do
  root="${root_and_sub%%:*}"
  sub="${root_and_sub#*:}"
  if [ -d "$root" ]; then
    sync_skills_dir "$root/$sub"
  fi
done
