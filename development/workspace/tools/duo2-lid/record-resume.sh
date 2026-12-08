#!/bin/sh
# Bounded diagnostic only: does not suspend, change input settings or emit events.
set -eu
out=${1:?output directory required}
seconds=${2:-180}
case "$out" in /*) ;; *) echo 'Use an absolute output directory' >&2; exit 2;; esac
case "$seconds" in ''|*[!0-9]*) exit 2;; esac
test "$seconds" -ge 5 && test "$seconds" -le 180
umask 077
mkdir "$out"
trace=/sys/kernel/tracing/instances/duo2-resume-$$
mkdir "$trace"
cleanup() {
    trap - EXIT INT TERM
    echo 0 > "$trace/tracing_on"
    for stats in "$trace"/per_cpu/cpu*/stats; do
        printf '\n%s\n' "$stats" >> "$out/trace-buffer-stats.txt"
        cat "$stats" >> "$out/trace-buffer-stats.txt"
    done
    cat "$trace/trace" > "$out/kernel-trace.txt"
    echo 0 > "$trace/events/enable"
    rmdir "$trace"
}
trap cleanup EXIT
trap 'exit 0' INT TERM
echo 0 > "$trace/tracing_on"
echo boot > "$trace/trace_clock"
echo 512 > "$trace/buffer_size_kb"
for event in power/suspend_resume power/device_pm_callback_start power/device_pm_callback_end drm/drm_vblank_event_delivered; do
    echo 1 > "$trace/events/$event/enable"
done
# Optional on other kernels. Log support explicitly, and share the PM/frame
# boot clock. Avoid verbose register-access tracing.
for event in msm_gpu_freq_change msm_gmu_freq_change msm_gpu_suspend msm_gpu_resume msm_gpu_submit_flush msm_gpu_submit_retired; do
    control="$trace/events/drm_msm_gpu/$event/enable"
    if test -f "$control"; then
        echo 1 > "$control"
        echo "enabled drm_msm_gpu/$event" >> "$out/gpu-events.txt"
    else
        echo "unavailable drm_msm_gpu/$event" >> "$out/gpu-events.txt"
    fi
done
echo 1 > "$trace/tracing_on"
date -u > "$out/start.txt"
cat /proc/sys/kernel/random/boot_id >> "$out/start.txt"
echo "Diagnostic active: $out"
deadline=$(($(date +%s) + seconds))
while test "$(date +%s)" -lt "$deadline"; do
    begin=$(date +%s.%N)
    rc=0
    # A property request exercises GNOME Shell's exported object. Success is
    # evidence of D-Bus responsiveness, not proof of visible frame presentation.
    reply=$(timeout 2 runuser -u felix -- env DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus \
        gdbus call --session --dest org.gnome.Shell --object-path /org/gnome/Shell \
        --method org.freedesktop.DBus.Properties.Get org.gnome.Shell OverviewActive 2>&1) || rc=$?
    end=$(date +%s.%N)
    printf '%s %s rc=%s %s\n' "$begin" "$end" "$rc" "$reply" >> "$out/shell-probes.log"
    printf 'shell_probe begin=%s end=%s rc=%s\n' "$begin" "$end" "$rc" > "$trace/trace_marker"
    sleep 1
done
