// SPDX-License-Identifier: GPL-3.0-only

import QtQuick
import QtQuick.VirtualKeyboard
import QtQuick.VirtualKeyboard.Components

KeyboardLayout {
    objectName: "duo2Alphabet"
    inputMode: InputEngine.InputMode.Latin
    keyWeight: 100

    KeyboardRow {
        Key { key: Qt.Key_Q; text: "q"; alternativeKeys: "1"; smallText: "1"; smallTextVisible: true }
        Key { key: Qt.Key_W; text: "w"; alternativeKeys: "2"; smallText: "2"; smallTextVisible: true }
        Key { key: Qt.Key_E; text: "e"; alternativeKeys: "3éèêë"; smallText: "3"; smallTextVisible: true }
        Key { key: Qt.Key_R; text: "r"; alternativeKeys: "4"; smallText: "4"; smallTextVisible: true }
        Key { key: Qt.Key_T; text: "t"; alternativeKeys: "5"; smallText: "5"; smallTextVisible: true }
        SplitGap {}
        Key { key: Qt.Key_Y; text: "y"; alternativeKeys: "6ýÿ"; smallText: "6"; smallTextVisible: true }
        Key { key: Qt.Key_U; text: "u"; alternativeKeys: "7úùûü"; smallText: "7"; smallTextVisible: true }
        Key { key: Qt.Key_I; text: "i"; alternativeKeys: "8íìîï"; smallText: "8"; smallTextVisible: true }
        Key { key: Qt.Key_O; text: "o"; alternativeKeys: "9óòôöõø"; smallText: "9"; smallTextVisible: true }
        Key { key: Qt.Key_P; text: "p"; alternativeKeys: "0"; smallText: "0"; smallTextVisible: true }
    }

    KeyboardRow {
        FillerKey { visible: homeRowGap.visible; weight: 25 }
        Key { key: Qt.Key_A; text: "a"; alternativeKeys: "áàâäãåæ"; weight: homeRowGap.visible ? 90 : 100 }
        Key { key: Qt.Key_S; text: "s"; alternativeKeys: "ßš"; weight: homeRowGap.visible ? 90 : 100 }
        Key { key: Qt.Key_D; text: "d"; weight: homeRowGap.visible ? 90 : 100 }
        Key { key: Qt.Key_F; text: "f"; weight: homeRowGap.visible ? 90 : 100 }
        Key { key: Qt.Key_G; text: "g"; weight: homeRowGap.visible ? 90 : 100 }
        FillerKey { visible: homeRowGap.visible; weight: 25 }
        SplitGap { id: homeRowGap }
        FillerKey { visible: homeRowGap.visible; weight: 25 }
        Key { key: Qt.Key_H; text: "h"; weight: homeRowGap.visible ? 100 : 125 }
        Key { key: Qt.Key_J; text: "j"; weight: homeRowGap.visible ? 100 : 125 }
        Key { key: Qt.Key_K; text: "k"; weight: homeRowGap.visible ? 100 : 125 }
        Key { key: Qt.Key_L; text: "l"; weight: homeRowGap.visible ? 100 : 125 }
        FillerKey { visible: homeRowGap.visible; weight: 75 }
    }

    KeyboardRow {
        ShiftKey { weight: lowerRowGap.visible ? 140 : 100 }
        Key { key: Qt.Key_Z; text: "z"; alternativeKeys: "ž"; weight: lowerRowGap.visible ? 90 : 100 }
        Key { key: Qt.Key_X; text: "x"; weight: lowerRowGap.visible ? 90 : 100 }
        Key { key: Qt.Key_C; text: "c"; alternativeKeys: "çč"; weight: lowerRowGap.visible ? 90 : 100 }
        Key { key: Qt.Key_V; text: "v"; weight: lowerRowGap.visible ? 90 : 100 }
        SplitGap { id: lowerRowGap }
        FillerKey { visible: lowerRowGap.visible; weight: 55 }
        Key { key: Qt.Key_B; text: "b" }
        Key { key: Qt.Key_N; text: "n"; alternativeKeys: "ñ" }
        Key { key: Qt.Key_M; text: "m" }
        BackspaceKey { weight: lowerRowGap.visible ? 145 : 200 }
    }

    SplitBottomRow {}
}
