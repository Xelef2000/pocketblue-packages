// SPDX-FileCopyrightText: 2026 Felix Niederer
// SPDX-License-Identifier: MIT

import QtQuick 2.15

import org.kde.plasma.plasma5support as Plasma5Support
import org.kde.plasma.private.mobileshell.quicksettingsplugin as QS

QS.QuickSetting {
    id: root

    text: i18n("Pen charging")
    icon: root.penState === "enabled" ? "battery-charging" : "battery-good"
    status: {
        if (root.penState === "enabled") {
            return i18n("On · tap to stop charging the pen");
        } else if (root.penState === "disabled") {
            return i18n("Off · tap to charge the pen");
        } else if (root.penState === "unavailable") {
            return i18n("Pen charger unavailable");
        }
        return i18n("Reading state…");
    }
    enabled: root.penState === "enabled"
    available: root.penState !== "unavailable"

    property string penState: "unknown"
    property bool busy: false

    readonly property string helper: "/usr/bin/surface-duo2-pen-charger"

    function refresh() {
        if (root.busy) {
            return;
        }
        root.busy = true;
        executable.connectSource(root.helper + " status");
    }

    function toggle() {
        if (root.busy || root.penState === "unknown" || root.penState === "unavailable") {
            return;
        }
        root.busy = true;
        const action = root.penState === "enabled" ? "off" : "on";
        executable.connectSource("/usr/bin/sudo -n " + root.helper + " " + action);
    }

    Plasma5Support.DataSource {
        id: executable
        engine: "executable"
        connectedSources: []

        onNewData: (sourceName, data) => {
            executable.disconnectSource(sourceName);

            const stdout = (data["stdout"] || "").trim();
            const exitCode = data["exit code"];

            if (sourceName.endsWith(" status")) {
                if (Number(exitCode) === 0 && (stdout === "enabled" || stdout === "disabled")) {
                    root.penState = stdout;
                } else {
                    root.penState = "unavailable";
                }
                root.busy = false;
                return;
            }

            // A state change command always refreshes the displayed state, even
            // when it failed. The card then shows the state that is really set.
            root.busy = false;
            root.refresh();
        }
    }

    Component.onCompleted: root.refresh()

    Timer {
        interval: 30000
        repeat: true
        running: true
        onTriggered: root.refresh()
    }
}
