# Surface Duo 2 Bluetooth address candidate

On the current Duo the Bluetooth service and `hci0` were present but BlueZ
listed no adapter. The kernel management interface reported that the
unconfigured Qualcomm controller lacked its public address. The stock
`persist` ext4 partition contains `/bluetooth/.bt_nv.bin`, with a three-byte
`01 01 06` header and six address bytes. The bytes are in Bluetooth wire order;
reversing them gives a valid public unicast address whose OUI is assigned to
Microsoft in the local OUI database. The Android vendor library copies those
bytes into its internal address buffer. Do not log, publish or commit the
record or the address.

`provision-address.py` defaults to a read-only check. It verifies Duo 2 DT
compatibility, exactly one Qualcomm UART Bluetooth controller, factory record
length/header and address validity, and management controller configuration.
It refuses unexpected manufacturer, additional missing options or ambiguous
controllers. `--apply` sends only the `Set Public Address` management command
for an unconfigured controller missing precisely that option; it supplies the
address in the kernel's wire byte order. An already configured controller is
never changed. Management events and timeouts are bounded. The address stays
in process memory and the Bluetooth management socket, not command-line
arguments or logs.

On Nov 30 the candidate's read-only check passed, then the runtime command was
applied once. BlueZ subsequently listed the controller and its reported address
matched the factory record; no identifier was saved in the evidence. A second
check made no change. This recovers the current boot only; it does not prove
persistence, reconnection, audio, behavior after rebind, or cold-boot ordering.

The service, wrapper and udev rule here are **staged only**: they have not been
packaged, enabled, installed or run on the Duo. The rule requests the service
on Bluetooth device addition; a marker gates it, and bounded systemd retries
cover discovery races. The wrapper uses a private mount namespace and mounts
persist read-only with `noload`, `nosuid`, `nodev`, and `noexec`; it unmounts on
exit. Confirm namespace and SELinux behavior, device ordering, retries, rebind,
and reboot in a rollback-capable hardware trial before deploying. Do not use
this service as a reason to unbind unrelated hardware. Test synthetic records
and management events with `python3 -m unittest discover -s tools/duo2-bluetooth`.
