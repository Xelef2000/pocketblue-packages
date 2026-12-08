#!/bin/sh
set -eu

cycles=${1:-20}
suspend_seconds=${2:-8}
settle_seconds=${3:-4}
rtc=/sys/class/rtc/rtc0/wakealarm
log=/var/tmp/duo2-suspend-stress.log
result=/var/tmp/duo2-suspend-stress.result

exec >>"$log" 2>&1

timestamp() {
	date '+%Y-%m-%d %H:%M:%S'
}

note() {
	printf '%s %s\n' "$(timestamp)" "$*"
}

fail() {
	note "FAIL cycle=$cycle: $*"
	printf 'FAIL cycle=%s: %s\n' "$cycle" "$*" >"$result"
	exit 1
}

service_active() {
	systemctl is-active --quiet "$1"
}

successful_suspends() {
	awk '/^success:/ { print $2 }' /sys/kernel/debug/suspend_stats
}

wait_for_completed_suspend() {
	previous=$1
	i=0
	while [ "$i" -lt 150 ]; do
		current=$(successful_suspends)
		[ "$current" -gt "$previous" ] && return 0
		sleep 0.2
		i=$((i + 1))
	done
	return 1
}

wait_for_suspend_service() {
	i=0
	while [ "$i" -lt 200 ]; do
		state=$(systemctl show -p ActiveState --value systemd-suspend.service)
		[ "$state" = inactive ] && break
		sleep 0.1
		i=$((i + 1))
	done
	[ "$i" -lt 200 ] || return 1
	[ "$(systemctl show -p Result --value systemd-suspend.service)" = success ]
}

wait_for_d6() {
	i=0
	while [ "$i" -lt 100 ]; do
		if [ "$(cat /sys/bus/spi/devices/spi0.0/ready 2>/dev/null || true)" = ready ]; then
			return 0
		fi
		sleep 0.1
		i=$((i + 1))
	done
	return 1
}

wait_for_service() {
	unit=$1
	i=0
	while [ "$i" -lt 100 ]; do
		service_active "$unit" && return 0
		sleep 0.1
		i=$((i + 1))
	done
	return 1
}

wait_for_wifi() {
	i=0
	while [ "$i" -lt 20 ]; do
		if nmcli -t -f GENERAL.STATE device show wlan0 2>/dev/null |
		   grep -q '^GENERAL.STATE:100'; then
			return 0
		fi
		sleep 1
		i=$((i + 1))
	done
	return 1
}

wait_for_bluetooth() {
	i=0
	while [ "$i" -lt 200 ]; do
		if bluetoothctl show 2>/dev/null |
		   grep -q '^[[:space:]]*Powered: yes$'; then
			return 0
		fi
		sleep 0.1
		i=$((i + 1))
	done
	return 1
}

cleanup() {
	printf '0' >"$rtc" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

case "$cycles:$suspend_seconds:$settle_seconds" in
	*[!0-9:]* | 0:* | *:0:* | *:*:0)
		echo "usage: $0 [positive-cycles] [positive-suspend-seconds] [positive-settle-seconds]" >&2
		exit 2
		;;
esac

: >"$log"
printf 'RUNNING\n' >"$result"
boot_id=$(cat /proc/sys/kernel/random/boot_id)
gdm_pid=$(pgrep -xo gdm || true)
note "START cycles=$cycles suspend_seconds=$suspend_seconds settle_seconds=$settle_seconds boot_id=$boot_id gdm_pid=${gdm_pid:-none}"

cycle=0
while [ "$cycle" -lt "$cycles" ]; do
	cycle=$((cycle + 1))
	note "BEGIN cycle=$cycle"
	printf '0' >"$rtc"
	printf '+%s' "$suspend_seconds" >"$rtc"
	note "ALARM cycle=$cycle value=$(cat "$rtc")"
	previous_suspends=$(successful_suspends)

	if ! systemctl suspend; then
		fail "systemctl suspend failed"
	fi
	wait_for_completed_suspend "$previous_suspends" ||
		fail "deep-suspend completion was not observed within 30 seconds"
	wait_for_suspend_service ||
		fail "systemd-suspend.service failed or its post hooks exceeded 20 seconds"

	printf '0' >"$rtc"
	sleep "$settle_seconds"

	[ "$(cat /proc/sys/kernel/random/boot_id)" = "$boot_id" ] ||
		fail "boot ID changed"
	[ -z "$gdm_pid" ] || [ "$(pgrep -xo gdm || true)" = "$gdm_pid" ] ||
		fail "GDM PID changed"
	[ "$(cat /sys/class/drm/card0-DSI-1/status)" = connected ] ||
		fail "DSI-1 disconnected"
	[ "$(cat /sys/class/drm/card0-DSI-2/status)" = connected ] ||
		fail "DSI-2 disconnected"
	wait_for_d6 || fail "D6 did not become ready within 10 seconds"

	for unit in \
		iptsd-duo2@left.service \
		iptsd-duo2@right.service \
		iptsd-duo2@pen.service \
		iio-sensor-proxy.service \
		surface-duo2-slpi.service \
		ssc-hinge-iio.service \
		bluetooth.service \
		NetworkManager.service; do
		wait_for_service "$unit" || fail "$unit did not become active within 10 seconds"
	done

	[ "$(cat /sys/bus/platform/devices/3d00000.gpu/power/control)" = auto ] ||
		fail "GPU runtime control was not restored to auto"
	[ "$(cat /sys/bus/platform/devices/3d6a000.gmu/power/control)" = auto ] ||
		fail "GMU runtime control was not restored to auto"
	wait_for_wifi || fail "Wi-Fi did not reconnect within 20 seconds"
	wait_for_bluetooth || fail "Bluetooth did not recover within 20 seconds"

	udc_state=$(cat /sys/class/udc/a600000.usb/state 2>/dev/null || true)
	case "$udc_state" in
		configured | suspended) ;;
		*) fail "USB gadget state is ${udc_state:-missing}" ;;
	esac

	note "PASS cycle=$cycle wake_irq=$(cat /sys/power/pm_wakeup_irq 2>/dev/null || true) wifi=connected usb=$udc_state"
done

note "PASS all=$cycles boot_id=$boot_id gdm_pid=${gdm_pid:-none}"
printf 'PASS cycles=%s boot_id=%s gdm_pid=%s\n' "$cycles" "$boot_id" "${gdm_pid:-none}" >"$result"
