#!/bin/sh
# Install the pen-charging quick setting over an active /usr and /etc.
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
dst=/usr/share/plasma/quicksettings/org.kde.duo2.quicksetting.pencharging

install -d "$dst/contents/ui"
install -m644 "$here/metadata.json" "$dst/metadata.json"
install -m644 "$here/main.qml" "$dst/contents/ui/main.qml"
install -m755 "$here/surface-duo2-pen-charger" /usr/bin/surface-duo2-pen-charger
install -m440 "$here/90-surface-duo2-pen-charger.sudoers" \
    /etc/sudoers.d/90-surface-duo2-pen-charger

echo "Installed the Surface Duo 2 pen-charging quick setting."
