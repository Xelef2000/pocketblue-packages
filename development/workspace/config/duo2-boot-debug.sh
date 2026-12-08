#!/bin/sh
set -u

out=/var/log/duo2-boot-debug.txt
{
	echo "=== $(date -u +%FT%TZ) ==="
	echo "--- cmdline ---"
	cat /proc/cmdline
	echo "--- UDC ---"
	find /sys/class/udc -maxdepth 2 -type f -o -type l 2>/dev/null
	ls -la /sys/class/udc 2>/dev/null
	echo "--- DWC3 platform devices ---"
	for dev in /sys/bus/platform/devices/0a6f8800.usb /sys/bus/platform/devices/0a600000.usb; do
		[ -e "$dev" ] || continue
		echo "$dev"
		readlink -f "$dev/driver" 2>&1 || true
		cat "$dev/modalias" 2>&1 || true
	done
	echo "--- deferred devices ---"
	mountpoint -q /sys/kernel/debug || mount -t debugfs none /sys/kernel/debug 2>/dev/null || true
	cat /sys/kernel/debug/devices_deferred 2>&1 || true
	echo "--- USB gadget ---"
	find /sys/kernel/config/usb_gadget -maxdepth 4 -print 2>/dev/null
	echo "--- Type-C ---"
	find /sys/class/typec -maxdepth 3 -print 2>/dev/null
	echo "--- USB devices ---"
	lsusb 2>&1 || true
	echo "--- interfaces ---"
	ip -br link 2>&1 || true
	echo "--- relevant dmesg ---"
	dmesg | grep -Ei 'usb|dwc3|udc|typec|qmp|pmic|role' || true
} >"$out" 2>&1
