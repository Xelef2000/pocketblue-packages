#!/bin/sh
# Bounded lock-screen wake diagnostic. Optional backtrace briefly pauses GNOME.
set -eu
out=${1:?absolute new output directory required}
seconds=${2:-180}
case "$out" in /*) ;; *) exit 2;; esac
case "$seconds" in ''|*[!0-9]*) exit 2;; esac
test "$seconds" -ge 5 && test "$seconds" -le 180
umask 077
mkdir "$out"
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
reader=
captured=0
cleanup() {
    trap - EXIT INT TERM
    if test -n "$reader"; then
        kill "$reader" 2>/dev/null || true
        wait "$reader" || true
    fi
}
trap cleanup EXIT
trap 'exit 0' INT TERM
python3 "$base/record-evdev.py" "$seconds" > "$out/evdev.jsonl" &
reader=$!
probe() {
    label=$1; shift
    begin=$(date +%s.%N)
    rc=0
    reply=$(timeout 2 runuser -u felix -- env DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus \
        gdbus call --session "$@" 2>&1) || rc=$?
    printf '%s %s %s rc=%s %s\n' "$begin" "$(date +%s.%N)" "$label" "$rc" "$reply" >> "$out/state.log"
    if test "$label" = locked && test "$rc" = 124 && test "$captured" = 0 && test -n "${DUO2_STALL_GDB_ROOT:-}"; then
        captured=1
        python3 "$base/capture-shell-backtrace.py" "$out" >> "$out/backtrace-launch.log" 2>&1 || true
    fi
}
deadline=$(($(date +%s) + seconds))
while test "$(date +%s)" -lt "$deadline"; do
    probe idle --dest org.gnome.Mutter.IdleMonitor --object-path /org/gnome/Mutter/IdleMonitor/Core --method org.gnome.Mutter.IdleMonitor.GetIdletime
    probe locked --dest org.gnome.ScreenSaver --object-path /org/gnome/ScreenSaver --method org.gnome.ScreenSaver.GetActive
    probe display --dest org.gnome.Mutter.DisplayConfig --object-path /org/gnome/Mutter/DisplayConfig --method org.freedesktop.DBus.Properties.Get org.gnome.Mutter.DisplayConfig PowerSaveMode
    sleep 0.5
done
