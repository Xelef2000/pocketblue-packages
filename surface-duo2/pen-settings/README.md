# Surface Duo 2 pen-charging quick setting

Adds a Plasma Mobile quick-settings card for the wireless pen charger.

- The card reads `/sys/devices/platform/pen-charger/state` through the
  `surface-duo2-pen-charger status` helper.
- Toggling runs `sudo -n /usr/bin/surface-duo2-pen-charger on|off`.
- The sudoers rule is limited to that one command and to the `wheel` group.
- The sysfs attribute remains root-owned; no global GPIO or regulator access is
  exposed to the desktop user.

On this image the Plasma Mobile quick-settings loader reads packages from
`/usr/share/plasma/quicksettings/`. The package is installed there as
`org.kde.duo2.quicksetting.pencharging`.

## Build

```sh
bash pocketblue-packages/scripts/build-duo2-pen-settings-rpm
```

## Deployment

Install the resulting RPM, then restart Plasma Mobile or reboot. If the card
does not appear, open the quick-settings editor and add **Pen charging** from
the disabled list.
