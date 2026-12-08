// SPDX-License-Identifier: GPL-3.0-only

import QtQuick
import QtQuick.VirtualKeyboard.Components

KeyboardLayout {
    objectName: "duo2Symbols"
    keyWeight: 100

    KeyboardRow {
        Key { key: Qt.Key_1; text: "1" }
        Key { key: Qt.Key_2; text: "2" }
        Key { key: Qt.Key_3; text: "3" }
        Key { key: Qt.Key_4; text: "4" }
        Key { key: Qt.Key_5; text: "5" }
        SplitGap {}
        Key { key: Qt.Key_6; text: "6" }
        Key { key: Qt.Key_7; text: "7" }
        Key { key: Qt.Key_8; text: "8" }
        Key { key: Qt.Key_9; text: "9" }
        Key { key: Qt.Key_0; text: "0" }
    }

    KeyboardRow {
        Key { key: Qt.Key_At; text: "@" }
        Key { key: Qt.Key_NumberSign; text: "#"; alternativeKeys: "№§" }
        Key { key: Qt.Key_Dollar; text: "$"; alternativeKeys: "€£¥¢₹" }
        Key { key: Qt.Key_Percent; text: "%"; alternativeKeys: "‰" }
        Key { key: Qt.Key_Ampersand; text: "&" }
        SplitGap {}
        Key { key: Qt.Key_Minus; text: "-"; alternativeKeys: "_–—" }
        Key { key: Qt.Key_Plus; text: "+"; alternativeKeys: "±×÷" }
        Key { key: Qt.Key_ParenLeft; text: "("; alternativeKeys: "[{<" }
        Key { key: Qt.Key_ParenRight; text: ")"; alternativeKeys: "]}>" }
        Key { key: Qt.Key_Slash; text: "/"; alternativeKeys: "\\|" }
    }

    KeyboardRow {
        Key { key: Qt.Key_Colon; text: ":"; alternativeKeys: ";" }
        Key { key: Qt.Key_Apostrophe; text: "'"; alternativeKeys: "‘’`" }
        Key { key: Qt.Key_QuoteDbl; text: "\""; alternativeKeys: "“”«»" }
        Key { key: Qt.Key_Asterisk; text: "*"; alternativeKeys: "^~" }
        Key { key: Qt.Key_Equal; text: "="; alternativeKeys: "≠≈" }
        SplitGap {}
        Key { key: Qt.Key_Exclam; text: "!"; alternativeKeys: "¡" }
        Key { key: Qt.Key_Question; text: "?"; alternativeKeys: "¿" }
        Key { key: Qt.Key_Underscore; text: "_"; alternativeKeys: "°…" }
        BackspaceKey { weight: 200 }
    }

    SplitBottomRow {}
}
