#!/bin/sh
# Countable AT-SPI signal headers only: no labels, text, or event bodies.
set -eu
out=${1:?absolute new output directory required}
seconds=${2:-180}
case "$out" in /*) ;; *) exit 2;; esac
case "$seconds" in ''|*[!0-9]*) exit 2;; esac
test "$seconds" -ge 5 && test "$seconds" -le 180
umask 077
mkdir "$out"
address=unix:path=/run/user/1000/at-spi/bus
timeout 5 runuser -u felix -- busctl --address="$address" --no-pager --no-legend list > "$out/clients.txt"
sender=$(awk '$3 == "gnome-shell" && $1 ~ /^:/ { print $1 }' "$out/clients.txt")
# Require one Shell connection; a replaced Shell invalidates this capture.
test "$(printf '%s\n' "$sender" | wc -l)" -eq 1
case "$sender" in :[0-9]*.[0-9]*) ;; *) exit 2;; esac
printf '%s\n' "$sender" > "$out/sender.txt"
date -Ins > "$out/start.txt"
rc=0
(
    ulimit -f 32768
    exec timeout -k 3 "$seconds" runuser -u felix -- \
        dbus-monitor --profile --address "$address" "type=signal,sender=$sender"
) > "$out/headers.tsv" 2> "$out/monitor.log" || rc=$?
printf '%s\n' "$rc" > "$out/returncode.txt"
date -Ins > "$out/end.txt"
# timeout is the expected end of a bounded recording. Other failures matter.
test "$rc" -eq 124
