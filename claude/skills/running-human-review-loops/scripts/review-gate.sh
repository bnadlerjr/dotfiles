#!/usr/bin/env bash
# Open a gated Plannotator TUI review and return its decision JSON on stdout.
# Usage: review-gate.sh <markdown-file>

set -euo pipefail

SCRIPT_NAME="$(basename "$0")"
readonly SCRIPT_NAME
TEMP_DIR=""
REVIEW_TERMINAL=""
REVIEW_STARTED=0
COMPLETED=0

cleanup() {
  local status=$?
  if [[ "$REVIEW_STARTED" -eq 1 && "$COMPLETED" -eq 0 ]]; then
    hc kill "$REVIEW_TERMINAL" >/dev/null 2>&1 || true
  fi
  [[ -z "$TEMP_DIR" ]] || rm -rf "$TEMP_DIR"
  return "$status"
}

usage() {
  cat >&2 <<EOF
Usage: $SCRIPT_NAME <markdown-file>

Opens the document in a gated plannotator-tui hc review, waits for its atomic
result, and prints that decision JSON on stdout.
EOF
}

die() {
  printf '%s: error: %s\n' "$SCRIPT_NAME" "$*" >&2
  exit 1
}

review_terminal_name() {
  local normalized
  normalized="$(printf '%s' "$HC_TERMINAL_ID" | tr '[:upper:]' '[:lower:]' | tr -c '[:alnum:]_' '-')"
  printf 'annotate-%s\n' "${normalized:0:23}"
}

main() {
  if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
    usage
    return 0
  fi
  [[ $# -eq 1 ]] || { usage; return 2; }

  local document="$1"
  [[ -f "$document" ]] || die "not a file: $document"
  [[ -n "${HC_TERMINAL_ID:-}" ]] || die "HC_TERMINAL_ID is not set; run inside herdr-core"
  command -v plannotator-tui >/dev/null 2>&1 || die "plannotator-tui is not on PATH"
  command -v hc >/dev/null 2>&1 || die "hc is not on PATH"

  local result_file
  TEMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/plannotator-review.XXXXXX")"
  trap cleanup EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  result_file="$TEMP_DIR/result.json"
  REVIEW_TERMINAL="$(review_terminal_name)"

  plannotator-tui hc open "$document" --gate --result-file "$result_file" >&2
  REVIEW_STARTED=1

  while [[ ! -s "$result_file" ]]; do
    if ! hc get "$REVIEW_TERMINAL" --json >/dev/null 2>&1; then
      [[ -s "$result_file" ]] && break
      die "review $REVIEW_TERMINAL ended without a result"
    fi
    sleep 0.2
  done

  cat "$result_file"
  COMPLETED=1
}

main "$@"
