# Phoc input mapping trial

`0001-duo-input-mapping.patch` targets Fedora Phoc 0.57.0-2 with wlroots
0.20.2. It is a hardware trial patch, not yet included by the integration RPM.

The live trial showed both virtual touchscreens mapped to DSI-2 even with
correct `WL_OUTPUT` udev properties. wlroots 0.20.2's libinput touch constructor
does not fill `wlr_touch.output_name`. Both Duo outputs also expose the same
EDID tuple, so GNOME's `output` setting cannot distinguish them.

The patch restores a udev connector lookup for ordinary devices. For the
exact Duo virtual touchscreen names, it selects DSI-1/DSI-2 and sets an
identity calibration in Phoc's libinput context. This keeps GNOME's global
tiled calibration intact. The combined virtual pen is mapped to the rectangle
covering both panels only when they are enabled, unrotated, equal-sized and
adjacent left-to-right. Otherwise Phoc's existing tablet mapping remains.

The pen mapping retains tablet events (pressure and tilt); it does not add
pointer emulation for clients without tablet protocol support.

Build against Fedora's source RPM with its existing 805.diff test fix. Hardware
confirmation is required before making this the deployment default.

Hardware validation on 2026-11-12: the corrected patch passed all 20 upstream
Phoc tests. The user subsequently confirmed finger touch, pen and eraser operation
on both panels in separate GTK3 diagnostic windows. Phosh shell pen interaction,
rotation and hinge behavior remain separate follow-up checks. The live trial is
selected through Felix's `.phoshdebug`; it is not yet included in the bootc image.
