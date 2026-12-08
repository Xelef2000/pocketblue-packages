// SPDX-FileCopyrightText: 2023 Plata Hill <plata.hill@kdemail.net>
// SPDX-FileCopyrightText: 2023 Devin Lin <devin@kde.org>
// SPDX-License-Identifier: LGPL-2.1-or-later

import QtQuick
import org.kde.kwin as KWin
import org.kde.plasma.private.mobileshell.shellsettingsplugin as ShellSettings
import org.kde.plasma.workspace.dbus as DBus

Item {
    id: root

    readonly property var workspace: KWin.Workspace
    readonly property bool docked: ShellSettings.Settings.convergenceModeEnabled
    property var splitOutput: null
    property var splitDesktop: null
    property var first: null
    property var second: null
    property int focusedPane: 0
    property bool changingPair: false

    function normalApp(window) {
        return window && window.normalWindow
            && window.resourceClass !== "xwaylandvideobridge";
    }

    function paneOf(window) {
        if (window && window === first) {
            return 0;
        }
        if (window && window === second) {
            return 1;
        }
        return -1;
    }

    function paneRect(output, desktop, pane) {
        const area = workspace.clientArea(workspace.MaximizeArea, output, desktop);
        // The physical hinge follows the output midpoint, even with asymmetric struts.
        const screen = output.geometry;
        if (screen.width >= screen.height) {
            const x = screen.x + Math.floor(screen.width / 2);
            return pane === 0 ? Qt.rect(area.x, area.y, x - area.x, area.height)
                              : Qt.rect(x, area.y, area.x + area.width - x, area.height);
        }
        const y = screen.y + Math.floor(screen.height / 2);
        return pane === 0 ? Qt.rect(area.x, area.y, area.width, y - area.y)
                          : Qt.rect(area.x, y, area.width, area.y + area.height - y);
    }

    function fits(window, output, desktop, pane) {
        // KWin reports maximized apps as immovable when moving maximized windows
        // is disabled. place() restores the app before setting its pane geometry.
        if (!normalApp(window) || window.transient
                || !window.resizeable || !window.minimizable || window.output !== output
                || !(window.onAllDesktops || window.desktops.indexOf(desktop) !== -1)) {
            return false;
        }
        const rect = paneRect(output, desktop, pane);
        return rect.width > 0 && rect.height > 0
            && window.minSize.width <= rect.width && window.minSize.height <= rect.height;
    }

    function maximizeNormally(window) {
        if (!normalApp(window)) {
            return;
        }
        if (docked) {
            window.noBorder = false;
            return;
        }
        if (!window.fullScreen && window.output && window.maximizable) {
            const area = workspace.clientArea(workspace.MaximizeArea, window);
            if (!sameRect(window.frameGeometry, area)) {
                window.frameGeometry = area;
            }
            window.noBorder = true;
            window.setMaximize(true, true);
        } else {
            window.noBorder = true;
        }
    }

    function place(window, pane) {
        if (window.minimized) {
            return;
        }
        window.noBorder = true;
        if (window.fullScreen) {
            window.fullScreen = false;
        }
        window.setMaximize(false, false);
        const rect = paneRect(splitOutput, splitDesktop, pane);
        if (!sameRect(window.frameGeometry, rect)) {
            window.frameGeometry = rect;
        }
    }

    function sameRect(a, b) {
        return Math.abs(a.x - b.x) < 1 && Math.abs(a.y - b.y) < 1
            && Math.abs(a.width - b.width) < 1 && Math.abs(a.height - b.height) < 1;
    }

    function layout() {
        if (!first || !second || !splitOutput) {
            return;
        }
        if (!fits(first, splitOutput, splitDesktop, 0)
                || !fits(second, splitOutput, splitDesktop, 1)) {
            endSplit(null);
            return;
        }
        place(first, 0);
        place(second, 1);
    }

    function showPair(window) {
        const peer = window === first ? second : first;
        changingPair = true;
        window.minimized = false;
        peer.minimized = false;
        layout();
        workspace.activeWindow = window;
        changingPair = false;
    }

    function endSplit(removed) {
        const windows = [first, second];
        first = null;
        second = null;
        splitOutput = null;
        splitDesktop = null;
        for (const window of windows) {
            if (window && window !== removed) {
                // Restore the normal mobile geometry before releasing decorations
                // when switching into Docked Mode.
                if (docked && window.maximizable) {
                    window.setMaximize(true, true);
                }
                maximizeNormally(window);
            }
        }
    }

    function showSplitMessage(message) {
        DBus.SessionBus.asyncCall({
            service: "org.kde.plasmashell",
            path: "/org/kde/osdService",
            iface: "org.kde.osdService",
            member: "showText",
            signature: "(ss)",
            arguments: ["view-split-left-right", message]
        });
    }

    function toggleSplit() {
        if (first) {
            // Recents minimizes both panes before invoking the global toggle.
            const resume = first.minimized && second.minimized
                ? (focusedPane === 0 ? first : second) : null;
            endSplit(null);
            if (resume) {
                resume.minimized = false;
                workspace.activeWindow = resume;
            }
            showSplitMessage(qsTr("Split screen off"));
            return;
        }
        const output = workspace.activeScreen;
        const desktop = workspace.currentDesktop;
        if (docked) {
            showSplitMessage(qsTr("Turn off Docked Mode to use split screen"));
            return;
        }
        if (!output || !desktop) {
            showSplitMessage(qsTr("Split screen is unavailable"));
            return;
        }

        // Prefer the active app, then visible apps in stacking order.
        const candidates = Array.from(workspace.stackingOrder).reverse();
        candidates.sort((a, b) => Number(a.minimized) - Number(b.minimized));
        const active = workspace.activeWindow;
        const activeIndex = candidates.indexOf(active);
        if (activeIndex !== -1) {
            candidates.splice(activeIndex, 1);
            candidates.unshift(active);
        }
        for (const left of candidates) {
            if (!fits(left, output, desktop, 0)) {
                continue;
            }
            const right = candidates.find(window => window !== left
                && fits(window, output, desktop, 1));
            if (right) {
                splitOutput = output;
                splitDesktop = desktop;
                first = left;
                second = right;
                focusedPane = 0;
                showPair(left);
                showSplitMessage(qsTr("Split screen on"));
                return;
            }
        }
        showSplitMessage(qsTr("Open two apps that support split screen"));
    }

    function handleActivation() {
        // Recents and Home can walk through multiple focus changes while hiding
        // apps. Use the final active window and leave the pair minimized on Home.
        const window = workspace.activeWindow;
        if (!normalApp(window) || window.minimized) {
            return;
        }
        if (first && second) {
            const pane = paneOf(window);
            if (pane !== -1) {
                focusedPane = pane;
                if (first.minimized || second.minimized) {
                    showPair(window);
                } else {
                    layout();
                }
                return;
            }

            if (workspace.currentDesktop === splitDesktop
                    && fits(window, splitOutput, splitDesktop, focusedPane)) {
                const outgoing = focusedPane === 0 ? first : second;
                if (focusedPane === 0) {
                    first = window;
                } else {
                    second = window;
                }
                // Focus is already on the replacement. Retire the old app
                // before restoring the peer so Recents still has both tasks.
                outgoing.minimized = true;
                maximizeNormally(outgoing);
                showPair(window);
                return;
            }
        }
        maximizeNormally(window);
    }

    function watchPane(watcher, previousGeometry) {
        const window = watcher.target;
        const pane = paneOf(window);
        if (pane < 0 || !splitOutput || window.minimized) {
            return;
        }
        // React when the client leaves its assigned rectangle, including after
        // a delayed Wayland commit. Ignore intermediate client sizes to avoid
        // a configure loop with size-constrained applications.
        if (!previousGeometry || sameRect(previousGeometry, paneRect(splitOutput, splitDesktop, pane))) {
            Qt.callLater(root.layout);
        }
    }

    onDockedChanged: {
        if (first) {
            endSplit(null);
        }
        for (const window of workspace.windows) {
            maximizeNormally(window);
        }
    }

    KWin.ShortcutHandler {
        name: "Duo2ToggleSplitScreen"
        text: qsTr("Toggle split screen")
        sequence: "Meta+Shift+S"
        onActivated: root.toggleSplit()
    }

    Instantiator {
        model: [root.first, root.second]
        delegate: Connections {
            id: paneWatcher
            required property var modelData
            target: modelData

            function onFrameGeometryChanged(oldGeometry) { root.watchPane(paneWatcher, oldGeometry); }
            function onMaximizedChanged() { root.watchPane(paneWatcher, null); }
            function onFullScreenChanged() { root.watchPane(paneWatcher, null); }
            function onDesktopsChanged() { Qt.callLater(root.layout); }
        }
    }

    Connections {
        target: root.splitOutput

        function onGeometryChanged() { Qt.callLater(root.layout); }
    }

    Connections {
        target: root.workspace.activeWindow

        function onFullScreenChanged() {
            if (root.paneOf(target) === -1) {
                root.maximizeNormally(target);
            }
        }

        function onMaximizedChanged() {
            if (root.paneOf(target) === -1 && target.maximizable) {
                root.maximizeNormally(target);
            }
        }
    }

    Connections {
        target: root.workspace

        function onWindowActivated(window) {
            if (!root.changingPair && root.normalApp(window)) {
                Qt.callLater(root.handleActivation);
            }
        }

        function onWindowAdded(window) {
            if (root.normalApp(window)) {
                window.interactiveMoveResizeFinished.connect(() => {
                    if (root.paneOf(window) === -1) {
                        root.maximizeNormally(window);
                    } else {
                        Qt.callLater(root.layout);
                    }
                });
                // The activation handler will place a newly focused app in
                // its pane. Apply normal placement to background windows.
                if (root.paneOf(window) === -1
                        && !(root.first && window === root.workspace.activeWindow)) {
                    root.maximizeNormally(window);
                }
            }
        }

        function onWindowRemoved(window) {
            if (root.paneOf(window) !== -1) {
                root.endSplit(window);
            }
        }

        function onScreensChanged() {
            if (root.first && root.workspace.screens.indexOf(root.splitOutput) === -1) {
                root.endSplit(null);
            }
            for (const window of root.workspace.windows) {
                if (root.paneOf(window) === -1) {
                    root.maximizeNormally(window);
                }
            }
            Qt.callLater(root.layout);
        }
    }
}
