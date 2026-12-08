// SPDX-License-Identifier: GPL-3.0-only

import QtQuick
import QtQuick.VirtualKeyboard.Components

KeyboardRow {

    SymbolModeKey { weight: 100 }
    ChangeLanguageKey {
        id: languageKey
        // Keep the left group's weight constant when only one language is enabled.
        weight: 75
    }
    FillerKey { weight: 75; visible: !languageKey.visible }
    Key { key: Qt.Key_Comma; text: ","; weight: 75 }
    SpaceKey { weight: gap.visible ? 250 : 450 }

    SplitGap { id: gap }

    SpaceKey { weight: 200; visible: gap.visible }
    Key { key: Qt.Key_Period; text: "."; alternativeKeys: ".!?"; weight: 75 }
    HideKeyboardKey { weight: 75 }
    EnterKey { weight: 150 }
}
