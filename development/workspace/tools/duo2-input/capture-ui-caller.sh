#!/bin/sh
# One-shot debugger capture of a native UI rebuild's JavaScript caller.
# Pauses GNOME at one breakpoint, prints its JS stack to the journal, detaches.
set -eu
out=${1:?absolute new directory required}
root=${DUO2_STALL_GDB_ROOT:?extracted GDB root required}
symbol=${DUO2_CALLER_SYMBOL:-st_button_set_label}
case "$symbol" in st_button_set_label|clutter_actor_destroy_all_children) ;; *) exit 2;; esac
case "$out" in /*) ;; *) exit 2;; esac
umask 077
mkdir "$out"
pid=$(pgrep -u 1000 -x gnome-shell)
case "$pid" in ''|*[!0-9]*) exit 2;; esac
printf '%s\n' "$pid" > "$out/pid.txt"
started=$(date +%s)
cat > "$out/commands.gdb" <<'GDB'
set pagination off
set breakpoint pending off
break @UI_SYMBOL@
commands
silent
printf "UI_CALLER_BREAKPOINT\n"
bt 12
call (void) gjs_dumpstack()
disable breakpoints
detach
quit
end
continue
GDB
sed -i "s/@UI_SYMBOL@/$symbol/" "$out/commands.gdb"
rc=0
LD_LIBRARY_PATH="$root/usr/lib64" timeout -s INT -k 5 85 "$root/usr/libexec/gdb" \
    --data-directory="$root/usr/share/gdb" -nx -nh -batch \
    -iex 'set auto-load off' -iex 'set debuginfod enabled off' \
    -ex "attach $pid" -x "$out/commands.gdb" > "$out/gdb.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$out/returncode.txt"
# GJS prints the caller to Shell's stderr (journal), not GDB's output.
timeout 8 journalctl -b --since "@$started" "_PID=$pid" --no-pager > "$out/shell.log" || true
if test -e "/proc/$pid/status"; then
    sed -n '/^State:/p; /^TracerPid:/p' "/proc/$pid/status" > "$out/target-after.txt"
fi
exit "$rc"
