# ModemManager suspend fix for the Duo 2

Backport upstream commit `0edcb916ad2b7267caf73bbd9a31e46da0727a00`
(base-manager: fix cleanup of multiplexed bearers) onto Fedora's
ModemManager 1.24.2-3.fc44 source RPM. The upstream change correctly includes
multiplexed capacity when counting active/connected bearers. It preserves the
assertion and fixes its invalid limit rather than hiding the failure.

On the Duo, inward lid closure caused the stock daemon to abort in
`mm_iface_modem_count_bearers()` during `mm_base_manager_cleanup()` on suspend.
Its automatic restart then reprobed the modem; cellular data became usable
approximately 16 seconds after wake. The SLPI lid wake itself succeeded.

Source:
https://github.com/linux-mobile-broadband/ModemManager/commit/0edcb916ad2b7267caf73bbd9a31e46da0727a00

The spec retains the Fedora runtime build, plugin set and tests (API HTML is optional), with release
`3.fc44.duo2.2`. Rebuild all matching binary subpackages together for an image
transaction; ModemManager requires an exactly matching ModemManager-glib.
No new suspend hook or modem power-down is introduced.

A targeted regression harness in `tools/modemmanager-fixes/` compiles the real
counting functions against fixture bearer lists. The unpatched function aborts
with zero non-multiplexed capacity and one active IPA multiplexed connection;
the patched function passes IPA, plain and mixed-list cases. This harness does
not replace the package test suite or live cellular suspend validation.

A subsequent quick-resume trial passed the bearer-count assertion but crashed in
`transaction_complete()` during netlink reconnection. Upstream commit
`9317cbc4702c7d6283e42a498cd9812e19eeccf3` caches the callback before hash-table
removal frees the transaction. Both patches are required in duo2.2. The separate
netlink regression compiles the real completion function: AddressSanitizer
reproduces the original use-after-free and reports no error with the fix.

Release `1.24.2-3.fc44.duo2.3` is rebuilt against Fedora 44 baseline
`glib2` and `glib2-devel` 2.88.0-1.fc44. This preserves the stock spec's build-time
library dependency checks while supporting the device's installed GLib 2.88.3.
The earlier duo2.2 package built against 2.88.4 cannot be installed into that
image; do not bypass its dependency check. All 32 package tests pass again.
