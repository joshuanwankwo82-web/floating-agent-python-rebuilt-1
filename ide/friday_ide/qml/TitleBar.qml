import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Title bar in the Chat panel's language: icon + bold title on the left,
// the menus, a command-centre pill in the middle, and only minimize and
// close on the right (no maximize). Drag anywhere empty to move.
Item {
    id: bar
    property var window
    implicitHeight: 36
    height: 36

    DragHandler {
        target: null
        onActiveChanged: if (active) bar.window.startSystemMove()
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 14
        anchors.rightMargin: 6
        spacing: 0

        // ---- identity -------------------------------------------------------
        Icon {
            Layout.preferredWidth: 15; Layout.preferredHeight: 15
            name: "code"
            color: ide.colors.fg_faint
        }
        Text {
            Layout.leftMargin: 8
            text: "IDE"
            color: ide.colors.fg_dim
            font.pixelSize: 12
            font.bold: true
        }
        Rectangle {
            Layout.leftMargin: 12
            Layout.rightMargin: 6
            Layout.preferredWidth: 1; Layout.preferredHeight: 16
            color: ide.colors.border
        }

        // ---- menus ------------------------------------------------------------
        Repeater {
            model: menuModel
            delegate: Item {
                required property var modelData
                required property int index
                Layout.preferredHeight: 26
                Layout.preferredWidth: label.implicitWidth + 18
                Rectangle {
                    anchors.fill: parent
                    radius: 8
                    color: menuHover.hovered || menu.visible ? ide.colors.hover : "transparent"
                    Behavior on color { ColorAnimation { duration: 110 } }
                }
                Text {
                    id: label
                    anchors.centerIn: parent
                    text: modelData.title
                    color: menuHover.hovered || menu.visible ? ide.colors.fg : ide.colors.fg_dim
                    font.pixelSize: 12
                    font.weight: menu.visible ? Font.DemiBold : Font.Normal
                }
                HoverHandler { id: menuHover; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: menu.popup(0, 30) }
                IdeMenu {
                    id: menu
                    Instantiator {
                        model: modelData.items
                        delegate: IdeMenuItem {
                            required property var modelData
                            text: modelData.label
                            shortcutText: modelData.shortcut
                            separator: modelData.separator
                            key: modelData.key
                        }
                        onObjectAdded: (i, obj) => menu.insertItem(i, obj)
                        onObjectRemoved: (i, obj) => menu.removeItem(obj)
                    }
                }
            }
        }

        Item { Layout.fillWidth: true; Layout.minimumWidth: 12 }

        // ---- command centre: Quick Open / command palette ----------------------
        Rectangle {
            Layout.preferredWidth: Math.max(180, Math.min(420, bar.width * 0.28))
            Layout.preferredHeight: 26
            radius: 13
            color: ccHover.hovered ? ide.colors.hover : ide.colors.input
            border.color: ccHover.hovered ? ide.colors.border : ide.colors.border_soft
            Behavior on color { ColorAnimation { duration: 110 } }
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 12
                anchors.rightMargin: 10
                spacing: 8
                Icon { Layout.preferredWidth: 13; Layout.preferredHeight: 13; name: "search"; color: ide.colors.fg_faint }
                Text {
                    Layout.fillWidth: true
                    text: ide.state.workspaceName
                    color: ide.colors.fg_dim
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                    elide: Text.ElideMiddle
                }
                Text { text: "Ctrl P"; color: ide.colors.fg_faint; font.pixelSize: 10 }
            }
            HoverHandler { id: ccHover; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: ide.call("quick_open", [""]) }
        }

        Item { Layout.fillWidth: true; Layout.minimumWidth: 12 }

        IconButton {
            width: 30; height: 26; radius: 8
            icon: "chat"; iconSize: 15
            tip: "Toggle Friday chat"
            active: ide.state.chatVisible
            onClicked: ide.call("toggle_chat", [])
        }
        Item { Layout.preferredWidth: 8 }

        // ---- window buttons: minimize + close only (like the Chat panel) ------
        Repeater {
            model: [
                { icon: "min", act: "minimize_to_pill", tip: "Minimize", danger: false },
                { icon: "close", act: "close_window", tip: "Close", danger: true }
            ]
            delegate: Item {
                id: wb
                required property var modelData
                Layout.preferredWidth: 34
                Layout.preferredHeight: 26
                Rectangle {
                    anchors.fill: parent
                    radius: 6
                    color: !wbHover.hovered ? "transparent"
                         : wb.modelData.danger ? Qt.rgba(0.83, 0.61, 0.62, 0.22) : ide.colors.hover
                    Behavior on color { ColorAnimation { duration: 110 } }
                }
                Icon {
                    anchors.centerIn: parent
                    width: 13; height: 13
                    name: wb.modelData.icon
                    color: wbHover.hovered ? (wb.modelData.danger ? ide.colors.danger : ide.colors.fg) : ide.colors.fg_dim
                }
                HoverHandler { id: wbHover; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: ide.call(wb.modelData.act, []) }
                ToolTip.visible: wbHover.hovered
                ToolTip.delay: 600
                ToolTip.text: wb.modelData.tip
            }
        }
    }
}
