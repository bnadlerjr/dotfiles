#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly SCRIPT_DIR
readonly SUBJECT="$SCRIPT_DIR/review-gate.sh"

fail() {
  printf 'FAIL: %s\n' "$*" >&2
  exit 1
}

make_case() {
  local root
  root="$(mktemp -d)"
  mkdir -p "$root/bin" "$root/tmp"
  printf '# Review\n' > "$root/review.md"
  printf '%s\n' "$root"
}

write_executable() {
  local path="$1"
  shift
  printf '%s\n' "$@" > "$path"
  chmod +x "$path"
}

test_returns_atomic_result_and_cleans_up() {
  local root output
  root="$(make_case)"
  # These single-quoted strings are the source of the fake executable; expansion happens there.
  # shellcheck disable=SC2016
  write_executable "$root/bin/plannotator-tui" \
    '#!/usr/bin/env bash' \
    'set -euo pipefail' \
    'result="${6}"' \
    '(sleep 0.1; printf '\''{"decision":"approved"}\n'\'' > "$result") &' \
    'exit 0'
  write_executable "$root/bin/hc" \
    '#!/usr/bin/env bash' \
    'exit 0'

  output="$(PATH="$root/bin:$PATH" TMPDIR="$root/tmp" HC_TERMINAL_ID=t123 "$SUBJECT" "$root/review.md")"

  [[ "$output" == '{"decision":"approved"}' ]] || fail "unexpected result: $output"
  [[ -z "$(find "$root/tmp" -mindepth 1 -print -quit)" ]] || fail "temporary files remain"
  rm -rf "$root"
}

test_reports_launch_failure() {
  local root stderr_file
  root="$(make_case)"
  stderr_file="$root/stderr"
  write_executable "$root/bin/plannotator-tui" \
    '#!/usr/bin/env bash' \
    'printf '\''launcher failed\n'\'' >&2' \
    'exit 17'
  write_executable "$root/bin/hc" \
    '#!/usr/bin/env bash' \
    'exit 0'

  if PATH="$root/bin:$PATH" TMPDIR="$root/tmp" HC_TERMINAL_ID=t123 "$SUBJECT" "$root/review.md" 2> "$stderr_file"; then
    fail "launch failure returned success"
  fi
  grep -q 'launcher failed' "$stderr_file" || fail "launch error was hidden"
  [[ -z "$(find "$root/tmp" -mindepth 1 -print -quit)" ]] || fail "temporary files remain after launch failure"
  rm -rf "$root"
}

test_reports_child_exit_without_result() {
  local root stderr_file
  root="$(make_case)"
  stderr_file="$root/stderr"
  write_executable "$root/bin/plannotator-tui" \
    '#!/usr/bin/env bash' \
    'exit 0'
  write_executable "$root/bin/hc" \
    '#!/usr/bin/env bash' \
    'exit 1'

  if PATH="$root/bin:$PATH" TMPDIR="$root/tmp" HC_TERMINAL_ID=t123 "$SUBJECT" "$root/review.md" 2> "$stderr_file"; then
    fail "missing result returned success"
  fi
  grep -q 'ended without a result' "$stderr_file" || fail "missing-result error was unclear"
  [[ -z "$(find "$root/tmp" -mindepth 1 -print -quit)" ]] || fail "temporary files remain after missing result"
  rm -rf "$root"
}

test_interrupt_kills_the_review_child() {
  local root process
  root="$(make_case)"
  # shellcheck disable=SC2016
  write_executable "$root/bin/plannotator-tui" \
    '#!/usr/bin/env bash' \
    'touch "$LAUNCHED"' \
    'exit 0'
  # shellcheck disable=SC2016
  write_executable "$root/bin/hc" \
    '#!/usr/bin/env bash' \
    'if [[ "$1" == "kill" ]]; then printf '\''%s\n'\'' "$2" >> "$KILLED"; exit 0; fi' \
    'exit 0'

  PATH="$root/bin:$PATH" TMPDIR="$root/tmp" HC_TERMINAL_ID=t123 \
    LAUNCHED="$root/launched" KILLED="$root/killed" \
    "$SUBJECT" "$root/review.md" > "$root/stdout" 2> "$root/stderr" &
  process=$!
  while [[ ! -f "$root/launched" ]]; do sleep 0.01; done
  kill -TERM "$process"
  wait "$process" 2>/dev/null || true

  grep -q '^annotate-t123$' "$root/killed" || fail "interrupt left the review child running"
  [[ -z "$(find "$root/tmp" -mindepth 1 -print -quit)" ]] || fail "temporary files remain after interrupt"
  rm -rf "$root"
}

test_returns_atomic_result_and_cleans_up
test_reports_launch_failure
test_reports_child_exit_without_result
test_interrupt_kills_the_review_child
printf '4 tests passed\n'
