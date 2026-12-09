#!/bin/bash
# 实现阶段禁止修改验收测试；写测试的会话用 ACCEPTANCE_UNLOCK=1 启动
set -euo pipefail

[ "${ACCEPTANCE_UNLOCK:-}" = "1" ] && exit 0

INPUT=$(cat)
FILE=$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // .tool_input.path // empty')
[ -z "$FILE" ] && exit 0

ROOT_DIR="${CLAUDE_PROJECT_DIR:-$PWD}"

norm_path() {
  local raw=$1
  local -a parts out=()
  local part
  if [ "${raw#/}" = "$raw" ]; then
    raw="${ROOT_DIR%/}/$raw"
  fi
  IFS='/' read -r -a parts <<< "$raw"
  for part in "${parts[@]}"; do
    case "$part" in
      ''|'.') continue ;;
      '..')
        if [ "${#out[@]}" -gt 0 ]; then
          unset "out[$((${#out[@]} - 1))]"
          out=("${out[@]}")
        fi
        ;;
      *) out+=("$part") ;;
    esac
  done
  if [ "${#out[@]}" -eq 0 ]; then
    printf '/\n'
  else
    printf '/%s' "${out[@]}"
    printf '\n'
  fi
}

ROOT_NORM=$(norm_path "$ROOT_DIR")
FILE_NORM=$(norm_path "$FILE")
ACCEPT_NORM="${ROOT_NORM%/}/acceptance"

if [ "$FILE_NORM" = "$ACCEPT_NORM" ] || [ "${FILE_NORM#"$ACCEPT_NORM"/}" != "$FILE_NORM" ]; then
  jq -n '{
    hookSpecificOutput: {
      hookEventName: "PreToolUse",
      permissionDecision: "deny",
      permissionDecisionReason: "acceptance/ 已冻结。如果认为测试有误，请停下来向用户说明。"
    }
  }'
fi
exit 0
