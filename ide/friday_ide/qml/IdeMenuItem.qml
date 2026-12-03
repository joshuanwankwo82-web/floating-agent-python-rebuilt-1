import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// One menu row: label, right-aligned shortcut. `key` = menus.py entry.
MenuItem {
    id: mi
    property string shortcutText: ""
    property string key: ""
    property bool separator: false
    property var run: null             // optional JS callback instead of key
    implicitHeight: separator ? 11 : 32
    enabled: !separator
    onTriggered: {
        if (run) run()
        else if (key) ide.invoke_menu(key)
    }
    leftPadding: 12
    rightPadding: 12
    contentItem: RowLayout {
        spacing: 18
        visible: !mi.separator
        Text {
            Layout.fillWidth: true
            text: mi.text
            color: mi.enabled ? ide.colors.fg : ide.colors.fg_faint
            font.pixelSize: 12
            elide: Text.ElideRight
        }
        Text {
            text: mi.shortcutText
            visible: text !== ""
            color: ide.colors.fg_faint
            font.pixelSize: 11
        }
    }
    background: Rectangle {
        radius: 8
        color: mi.highlighted && !mi.separator ? ide.colors.hover : "transparent"
        Rectangle {
            visible: mi.separator
            anchors.verticalCenter: parent.verticalCenter
            x: 8; width: parent.width - 16; height: 1
            color: ide.colors.border_soft
        }
    }
}
