#!/bin/sh
# The command-line contract of the image's own commands and build scripts (command standard §5), run on the
# host without a device or the build VM: only what never reboots, never builds and never changes the host.
# Usage: tests/cli.sh   (exit 0 when every case passes; each failure is printed)
set -u
root="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
fails=0
fail() { echo "FAIL: $*" >&2; fails=$((fails + 1)); }
run() { out="$("$@" 2>"$tmp/err")"; rc=$?; err="$(cat "$tmp/err")"; }
power="$root/image/mkosi.conf.d/65-power/mkosi.extra/usr/lib/blackbird/power"

run "$power" --help
[ "$rc" = 0 ] && [ "$(printf '%s\n' "$out" | head -1 | cut -d: -f1)" = /usr/lib/blackbird/power ] || fail "power --help: exit $rc"
run "$power" --odw-no-such-flag
[ "$rc" = 2 ] || fail "power unknown flag: exit $rc"
case "$err" in *"error input.invalid:"*"hint: "*"fix: /usr/lib/blackbird/power --help"*) ;; *) fail "power unknown flag: '$err'" ;; esac
# No such mode here (no boot-modes.d on the host): refused before anything restarts.
run "$power" no-such-mode
[ "$rc" = 2 ] || fail "power unknown mode: exit $rc"
case "$err" in *"error mode.unknown:"*"fix: /usr/lib/blackbird/power --list"*) ;; *) fail "power unknown mode: '$err'" ;; esac
run "$power" ../x
[ "$rc" = 2 ] || fail "power path as mode: exit $rc"

# Build scripts say on stderr what failed and what to run when a step fails: the image definition's and the
# virtual board's support package's (the BSP this root checks against the contract).
found=0
for s in "$root"/image/mkosi.conf.d/*/*.chroot "$root"/image/mkosi.profiles/*/scripts/*.chroot \
  "$root"/../emulator/export/bsp/scripts/*.chroot; do
  [ -f "$s" ] || continue
  found=$((found + 1))
  # shellcheck disable=SC2016  # the pattern matches the script's own $rc, unexpanded
  if ! grep -q '^trap on_exit EXIT' "$s" || ! grep -q '^  \[ "\$rc" = 0 \] || echo ".*" >&2$' "$s"; then
    fail "${s##*/}: no message on stderr"
  fi
done
[ "$found" -ge 3 ] || fail "build scripts: found $found, expected the slim, session and test_power scripts"

[ "$fails" = 0 ] && echo "tests/cli.sh: every case passes" >&2
[ "$fails" = 0 ]
