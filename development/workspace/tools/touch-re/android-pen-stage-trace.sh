#!/system/bin/sh
# Private diagnostics for the pinned stock Android library. Registers disabled
# events for --probe; --capture must only be used after the user's readiness.
# No process restart, ptrace attachment, input injection or global trace reset.
# --probe-upstream / --capture-upstream additionally observe interpolation input
# and the smoothing list head. RunPositionFilter still observes each list item.
set -eu

mode=${1:-}
upstream=0
position=0
gates=0
features=0
interpolation=0
geometry=0
case "$mode" in
    --probe-geometry) upstream=1; position=1; gates=1; interpolation=1; geometry=1; mode=--probe;;
    --capture-geometry) upstream=1; position=1; gates=1; interpolation=1; geometry=1; mode=--capture;;
    --probe-interpolation) upstream=1; position=1; gates=1; interpolation=1; mode=--probe;;
    --capture-interpolation) upstream=1; position=1; gates=1; interpolation=1; mode=--capture;;
    --probe-features) upstream=1; position=1; gates=1; features=1; mode=--probe;;
    --capture-features) upstream=1; position=1; gates=1; features=1; mode=--capture;;
    --probe-gates) upstream=1; position=1; gates=1; mode=--probe;;
    --capture-gates) upstream=1; position=1; gates=1; mode=--capture;;
    --probe-position) upstream=1; position=1; mode=--probe;;
    --capture-position) upstream=1; position=1; mode=--capture;;
    --probe-upstream) upstream=1; mode=--probe;;
    --capture-upstream) upstream=1; mode=--capture;;
esac
case "$mode" in --probe|--capture) ;; *) echo 'Use --probe or --capture SECONDS NEW_OUTPUT_DIRECTORY' >&2; exit 2;; esac
trace_root=/sys/kernel/tracing
group=duo2_pen_diag
instance=$trace_root/instances/$group
library=/vendor/lib64/c1/libsurfacetouch_c1.so
expected=bd74deec006f9e20104585ebf5a44228c924593f38218c3e8718001ef4f3ad17
service=vendor.surface.touchpen@1.3-service
definitions=''

[ "$(id -u)" = 0 ] || { echo 'Requires device root' >&2; exit 1; }
actual=$(sha256sum "$library")
[ "${actual%% *}" = "$expected" ] || { echo 'Unverified library' >&2; exit 1; }
pid=$(pidof "$service")
case "$pid" in ''|*[!0-9]*) echo 'Expected one service PID' >&2; exit 1;; esac
[ ! -e "$instance" ] || { echo 'Diagnostic instance already exists; investigate first' >&2; exit 1; }
if grep -q "$group/" "$trace_root/uprobe_events"; then
    echo 'Diagnostic events already exist; investigate first' >&2
    exit 1
fi
if [ "$mode" = --capture ]; then
    seconds=${2:-}
    case "$seconds" in ''|*[!0-9]*) exit 2;; esac
    [ "$seconds" -ge 1 ] && [ "$seconds" -le 90 ] || exit 2
    output=${3:-}
    case "$output" in /data/local/tmp/duo2-pen-stages-*) ;; *) echo 'Unexpected output prefix' >&2; exit 2;; esac
    suffix=${output#/data/local/tmp/duo2-pen-stages-}
    case "$suffix" in ''|*[!a-zA-Z0-9_-]*) echo 'Invalid output name' >&2; exit 2;; esac
    [ ! -e "$output" ] || { echo 'Output already exists' >&2; exit 1; }
fi

mkdir "$instance"
cleanup() {
    # Only this invocation's instance and successfully registered events.
    echo 0 > "$instance/tracing_on" || true
    if [ -e "$instance/events/$group/enable" ]; then
        echo 0 > "$instance/events/$group/enable" || true
    fi
    for event in $definitions; do
        echo "-:$group/$event" >> "$trace_root/uprobe_events" || true
    done
    rmdir "$instance" || true
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM
echo 0 > "$instance/tracing_on"

register() {
    name=$1
    offset=$2
    # Only scalar fields with verified ABI offsets. Raw pointer allows matching
    # reports between these stages; capture remains private.
    echo "p:$group/$name $library:$offset report=%x1:u64 x=+0(%x1):s32 y=+4(%x1):s32 counter=+8(%x1):u8 tick=+32(%x1):u32 category=+168(%x1):u32 correction_x=+36(%x1):s32 correction_y=+40(%x1):s32 mode=+148(%x1):u32" >> "$trace_root/uprobe_events"
    definitions="$definitions $name"
    [ "$(cat "$instance/events/$group/$name/enable")" = 0 ] || exit 1
}
register_fields() {
    name=$1
    offset=$2
    fields=$3
    echo "p:$group/$name $library:$offset $fields" >> "$trace_root/uprobe_events"
    definitions="$definitions $name"
    [ "$(cat "$instance/events/$group/$name/enable")" = 0 ] || exit 1
}
if [ "$interpolation" = 1 ]; then
    # Read-only, pinned ABI scalar state. Signed pairs are preserved as raw
    # 64-bit unions; no pointers/history lists are followed. Mode entry observes
    # the old timer; offset entry observes the state machine's resulting mode.
    interpolation_fields='object=%x0:u64 counter=+8(%x1):u8 tick=+32(%x1):u32 category=+168(%x1):u32 report_state=+160(%x1):u32 valid=+182(%x1):u8 pair_bits=+132(%x1):u32 hold=+188(%x1):u8 report_mode=+148(%x1):u32 xy_bits=+0(%x1):u64 correction_bits=+36(%x1):u64 methods_bits=+140(%x1):u64 previous_mode=+256(%x0):u32 mode=+260(%x0):u32 stamp=+264(%x0):u64 prior_category=+160(%x0):u32 previous_correction_bits=+168(%x0):u64 retained_correction_bits=+192(%x0):u64 previous_xy_bits=+216(%x0):u64 retained_methods_bits=+224(%x0):u64'
    register_fields interpolation_mode 0x5eba8c "$interpolation_fields noisy_mode=%x2:u32"
    register_fields interpolation_offset 0x5ec9fc "$interpolation_fields"
    register_fields interpolation_triangle 0x5ec640 "$interpolation_fields"
fi
register pre_filter 0x64b1a4
if [ "$geometry" = 1 ]; then
    register_fields position_geometry 0x66b8f0 'object=%x0:u64 counter=+0(%x1):u32 previous_x_bits=+2528(%x0):u64 previous_y_bits=+2536(%x0):u64 current_x_bits=+2544(%x0):u64 current_y_bits=+2552(%x0):u64'
fi
register pre_offset 0x64a600
register pre_jitter 0x64a090
if [ "$upstream" = 1 ]; then
    register pre_interpolation 0x5eae74
    register pre_smoothing 0x64a19c
fi
if [ "$position" = 1 ]; then
    # IEEE754 doubles are captured as raw bits, not interpreted by tracefs.
    # row3 is only meaningful as the selected prediction when method=3.
    register_fields position_model 0x67f750 'object=%x0:u64 input=%x1:u64 counter=+0(%x1):u32 model=%x4:u32 method=%x5:u32 history=%x6:u8 flags=+688(%x1):u64'
    register_fields position_combine 0x66fa8c 'object=%x0:u64 model=%x5:u32 method=%x6:u32 coarse_x=+0(%x1):u64 coarse_y=+0(%x2):u64 row3_x=+48(%x3):u64 row3_y=+56(%x3):u64'
    register_fields position_offset 0x66b8f0 'object=%x0:u64 input=%x1:u64 counter=+0(%x1):u32 tilt=+96(%x2):u16 azimuth=+98(%x2):u16 valid=+129(%x2):u8 entry=+2364(%x0):u8 previous=+2904(%x0):u32 h0=+2864(%x0):u64 h1=+2872(%x0):u64 h2=+2880(%x0):u64 h3=+2888(%x0):u64 h4=+2896(%x0):u64'
fi
if [ "$gates" = 1 ]; then
    register_fields host_lift_reset 0x3617ec 'object=%x0:u64'
    register_fields position_reset 0x663d6c 'object=%x0:u64 history_x=+48(%x0):u64 history_y=+56(%x0):u64 remaining=+64(%x0):u32 recovery=+68(%x0):u32 force=+72(%x0):u8'
    register_fields position_logic 0x66f72c 'object=%x0:u64 input=%x1:u64 counter=+0(%x1):u32 source=+688(%x1):u8 ring_available=+3375(%x0):u8 aux=%x2:u64 selector_x=+3652(%x2):u32 selector_y=+3656(%x2):u32 method_x=+3660(%x2):u32 method_y=+3664(%x2):u32 remaining=+1552(%x2):u32 recovery=+1556(%x2):u32 force=+1560(%x2):u8'
    register_fields ring_force 0x663810 'object=%x0:u64 remaining=+16(%x0):u32 recovery=+20(%x0):u32 force=+24(%x0):u8'
fi

if [ "$features" = 1 ]; then
    register_fields position_voltage 0x680828 'object=%x0:u64 input=%x1:u64 counter=+0(%x1):u32 voltage_bits=+1012(%x1):u32 reference_bits=+296(+16(%x0)):u32'
    # At combination entry both predictor input arrays are still present.
    # Capture raw Entry unions, including missing-value tags; do not turn them
    # into doubles or assume every slot was used by the selected model.
    for axis in x y; do
        case "$axis" in x) base=2960;; y) base=3160;; esac
        fields='object=%x0:u64 model=%x5:u32 method=%x6:u32'
        i=0
        while [ "$i" -lt 25 ]; do
            off=$((base + i * 8))
            fields="$fields f$i=+$off(%x0):u64"
            i=$((i + 1))
        done
        register_fields "position_features_$axis" 0x66fa8c "$fields"
    done
fi

if [ "$mode" = --probe ]; then
    for event in $definitions; do cat "$instance/events/$group/$event/format"; done
    echo "Disabled probe definitions accepted; service PID $pid; cleaning up."
    exit 0
fi

umask 077
mkdir "$output"
printf '%s\n' "$pid" > "$output/service-pid-before.txt"
cat /proc/sys/kernel/random/boot_id > "$output/boot-id-before.txt"
cat /proc/uptime > "$output/uptime-before.txt"
echo mono > "$instance/trace_clock"
# Bounded per-CPU ring. Save overrun statistics; never silently treat loss as a
# valid sample stream. No trace_pipe worker or background logger to tear down.
echo 8192 > "$instance/buffer_size_kb"
tids=''
for task in /proc/"$pid"/task/*; do tids="$tids ${task##*/}"; done
echo "$tids" > "$instance/set_event_pid"
cat "$instance/set_event_pid" > "$output/thread-filter.txt"
grep "$group/" "$trace_root/uprobe_events" > "$output/probe-definitions.txt"
echo 1 > "$instance/events/$group/enable"
echo 1 > "$instance/tracing_on"
echo "Pen stage trace enabled for $seconds seconds."
sleep "$seconds"
echo 0 > "$instance/tracing_on"
echo 0 > "$instance/events/$group/enable"
cat "$instance/trace" > "$output/stages.txt"
for stats in "$instance"/per_cpu/cpu*/stats; do
    printf '%s\n' "$stats"
    cat "$stats"
done > "$output/buffer-statistics.txt"
pidof "$service" > "$output/service-pid-after.txt"
for task in /proc/"$pid"/task/*; do echo "${task##*/}"; done > "$output/threads-after.txt"
cat /proc/sys/kernel/random/boot_id > "$output/boot-id-after.txt"
cat /proc/uptime > "$output/uptime-after.txt"
[ "$(cat "$output/service-pid-after.txt")" = "$pid" ] || { echo 'Service PID changed' >&2; exit 1; }
cmp "$output/boot-id-before.txt" "$output/boot-id-after.txt"
echo "Trace saved to $output; cleaning up diagnostic events."
