#!/bin/bash
# Install split screen over an active read/write /usr overlay.
set -euo pipefail

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
kwin=${DESTDIR:-}/usr/share/kwin
tasks=$kwin/effects/mobiletaskswitcher/contents/ui
policy=$kwin/scripts/convergentwindows/contents/ui/main.qml
card=${DESTDIR:-}/usr/share/plasma/quicksettings/org.kde.duo2.quicksetting.splitscreen

test -f "$tasks/Task.qml"
test -f "$tasks/TaskSwitcher.qml"
test -f "$policy"

# Restore stock app cards and install the global Recents control.
install -m644 "$here/Task.qml" "$tasks/Task.qml"
install -m644 "$here/TaskSwitcher.qml" "$tasks/TaskSwitcher.qml"
install -m644 "$here/convergentwindows-main.qml" "$policy"
rm -f -- "$card/metadata.json" "$card/contents/ui/main.qml"

echo 'Installed Plasma Mobile split screen in Recents.'
