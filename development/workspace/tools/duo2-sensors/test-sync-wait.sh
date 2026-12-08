#!/bin/bash
set -euo pipefail
root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
src=${LIBSSC_SOURCE:-"$root/artifacts/sleep-lid-20261112/libssc"}
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
mkdir "$tmp/src"
cp "$src/src/libssc-common.c" "$src/src/libssc-common-private.h" "$tmp/src/"
# libssc-common.c itself does not use QMI; the private header includes it.
touch "$tmp/src/libqmi-glib.h"
if [[ ${LIBSSC_WAIT_ORIGINAL:-0} != 1 ]]; then
  patch -s -d "$tmp" -p1 < "$root/tools/duo2-sensors/libssc-sync-wait.patch"
fi
${CC:-/usr/bin/cc} -Wall -Wextra -Wno-unused-parameter -I"$tmp/src" \
  "$tmp/src/libssc-common.c" "$root/tools/duo2-sensors/test-sync-wait.c" \
  $(pkg-config --cflags --libs gio-2.0) -o "$tmp/test-sync-wait"
timeout 5 "$tmp/test-sync-wait"
