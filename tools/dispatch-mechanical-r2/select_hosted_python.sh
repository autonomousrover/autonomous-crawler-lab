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

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  set -euo pipefail
  candidates=(/usr/bin/python3)
  if [[ -n "${RUNNER_TOOL_CACHE:-}" ]]; then
    shopt -s nullglob
    candidates+=("$RUNNER_TOOL_CACHE"/Python/*/x64/bin/python)
  fi
  if python="$(select_hosted_python "${candidates[@]}")"; then
    exec "$python" -B "${BASH_SOURCE[0]%/*}/hosted_dispatch.py"
  fi
  mkdir "$DISPATCH_EVIDENCE"
  mkdir "$DISPATCH_EVIDENCE/summary"
  printf '%s\n' '{"status":"failed","phase":"orchestration-python","launcher_python":null,"eligible_final_verdict":false,"files":[],"error":"Installed Python 3.11+ with safe tar extraction is unavailable"}' > "$DISPATCH_EVIDENCE/summary/result-index.json"
  exit 1
fi
