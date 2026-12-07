#!/usr/bin/env bash
# Select an installed orchestration interpreter. The native runtime is a separate phase.
select_hosted_python() {
  local candidate
  for candidate in "$@"; do
    if [[ -x "$candidate" ]] && "$candidate" -I -c 'import sys, tarfile; raise SystemExit(not (sys.version_info >= (3, 11) and hasattr(tarfile, "data_filter")))' >/dev/null 2>&1; then
      printf '%s\n' "$candidate"
      return 0
    fi
  done
  return 1
}

run_hosted_python() {
  # Hide the history credential before any interpreter probe; restore only for main.
  set +x
  local task_history_token="${MECHANICAL_R2_HISTORY_TOKEN:-}"
  export -n task_history_token
  unset MECHANICAL_R2_HISTORY_TOKEN
  local task_python
  if task_python="$(select_hosted_python "$@")"; then
    if [[ -n "$task_history_token" ]]; then
      MECHANICAL_R2_HISTORY_TOKEN="$task_history_token" exec "$task_python" -B -E -s "${BASH_SOURCE[0]%/*}/hosted_dispatch.py"
    else
      exec "$task_python" -B "${BASH_SOURCE[0]%/*}/hosted_dispatch.py"
    fi
  fi
  mkdir "$DISPATCH_EVIDENCE"
  mkdir "$DISPATCH_EVIDENCE/summary"
  printf '%s\n' '{"status":"failed","phase":"orchestration-python","launcher_python":null,"eligible_final_verdict":false,"files":[],"error":"Installed Python 3.11+ with safe tar extraction is unavailable"}' > "$DISPATCH_EVIDENCE/summary/result-index.json"
  return 1
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  set -euo pipefail
  candidates=(/usr/bin/python3)
  if [[ -n "${RUNNER_TOOL_CACHE:-}" ]]; then
    shopt -s nullglob
    candidates+=("$RUNNER_TOOL_CACHE"/Python/*/x64/bin/python)
  fi
  run_hosted_python "${candidates[@]}"
fi
