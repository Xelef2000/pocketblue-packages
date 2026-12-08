#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
out="$root/artifacts/boot-logs/$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$out"
adb wait-for-device
adb shell getprop > "$out/properties.txt" || true
adb shell dmesg > "$out/dmesg.txt" || true
adb shell 'cat /sys/fs/pstore/* 2>/dev/null' > "$out/pstore.txt" || true
adb logcat -d -b all > "$out/logcat.txt" || true
printf '%s\n' "$out"
