# Duo 2 cellular suspend regression

The Fedora 1.24.2 daemon aborts when processing PrepareForSleep while an IPA
multiplexed bearer is connected: mm_base_manager_cleanup calls the active-bearer
counter, which compares the total against only non-multiplexed capacity.

The untouched upstream fix is packaged in
`pocketblue-packages/surface-duo2/modemmanager/`:
https://github.com/linux-mobile-broadband/ModemManager/commit/0edcb916ad2b7267caf73bbd9a31e46da0727a00

`check-bearer-count.py ORIGINAL PATCHED` extracts and compiles the actual source
counting functions with a minimal fixture list. It requires the original IPA
case to abort and the fixed IPA, ordinary and mixed cases to succeed. The
fixture is not a modem emulator; live validation must include logind's
PrepareForSleep path, a connected bearer before suspend, unchanged daemon PID,
and cellular-only traffic after resume. Directly starting suspend.target misses
the logind notification and cannot reproduce this crash reliably.

The device's modem firmware remains running in suspend. The supported
`--test-quick-suspend-resume` mode is a separate performance trial: preserve
modem objects and refresh their state on wake. It still uses the corrected
bearer counter. Do not confuse a service restart/reconnect with a passing
uninterrupted modem lifecycle.
