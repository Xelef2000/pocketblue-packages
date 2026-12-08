# Surface Duo 2 Plasma Mobile trial

This is a private Fedora 44/aarch64 trial beside GNOME/GDM. Do not run the generic
Pocketblue desktop-removal recipe on this deployment. Keep kernel, initramfs,
firmware, device configuration and rescue payloads unchanged.

KWin 6.8.2 supports per-device OutputName, CalibrationMatrix and MapToWorkspace
in its Libinput configuration. `kcminputrc` supplies defaults for the exact Duo
virtual touch and pen devices. Touch calibration is identity within KWin, and
both panels have explicit connector names. The combined pen spans the workspace.
This assumes two equal portrait panels side-by-side and no external monitors;
verify the output layout and physical input before treating it as working.
Global GNOME/Mutter udev mapping is preserved. Existing user KWin settings take
precedence over these defaults and must be inspected before a trial.

The prior Phosh trial encountered a GPU/GMU fault. Changing compositor does not
establish that the shared kernel/Mesa fault is fixed. Keep recovery available.

Sources inspected: KDE KWin v6.8.2 `src/backends/libinput/{device,connection}.cpp`
and `device.h` from invent.kde.org; exact copies are in the local trial artifacts.

Live trial finding: the right touch device had empty outputName on first login,
despite these defaults. Explicit native KWin output assignment persisted an
OutputUuid and survived reconfigure. Provision/verify per-user output UUIDs
against the running outputs; do not assume OutputName defaults alone suffice.
Also verify DSI-1 is positioned left of DSI-2 for combined pen coordinates.
