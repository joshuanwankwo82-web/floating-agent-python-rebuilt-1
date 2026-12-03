import QtQuick
import QtQuick.Controls.Basic

// A small themed menu. items: [{id, label, icon, tint, danger, checked}]
// Emits picked(id). Open with openAt(item, x, y).
Popup {
    id: menu
    property var items: []
    signal picked(string id)

    padding: 5
    width: Math.max(170, col.implicitWidth + 10)
    modal: false
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside

    function openAt(item, px, py) {
        var p = item.mapToItem(menu.parent, px, py)
        x = Math.max(4, Math.min(p.x, menu.parent.width - width - 4))
        y = Math.max(4, Math.min(p.y, menu.parent.height - implicitHeight - 4))
        open()
    }

    enter: Transition {
        ParallelAnimation {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 130; easing.type: Easing.OutCubic }
            NumberAnimation { property: "scale"; from: 0.96; to: 1; duration: 150; easing.type: Easing.OutCubic }
        }
    }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 100 } }

    background: Rectangle {
        radius: 10
        color: theme.panel
        border.color: theme.border
    }

    contentItem: Column {
        id: col
        spacing: 1
        Repeater {
            model: menu.items
            delegate: Rectangle {
                id: entry
                required property var modelData
                visible: !modelData.separator
                width: col.width > 0 ? Math.max(col.width, implicitWidth) : implicitWidth
                implicitWidth: rowItems.implicitWidth + 24
                height: modelData.separator ? 0 : 32
                radius: 7
                color: hov.hovered ? theme.hover : "transparent"
                Behavior on color { ColorAnimation { duration: 100 } }
                Row {
                    id: rowItems
                    anchors { left: parent.left; leftMargin: 10; verticalCenter: parent.verticalCenter }
                    spacing: 10
                    Icon {
                        visible: !!entry.modelData.icon
                        name: entry.modelData.icon || "dot"
                        size: 15
                        color: entry.modelData.danger ? theme.danger
                             : (entry.modelData.tint ? entry.modelData.tint : theme.fg_dim)
                        anchors.verticalCenter: parent.verticalCenter
                    }
                    Text {
                        text: entry.modelData.label || ""
                        color: entry.modelData.danger ? theme.danger : theme.fg
                        font.pixelSize: 13
                        font.bold: !!entry.modelData.checked
                        anchors.verticalCenter: parent.verticalCenter
                    }
                }
                Icon {
                    visible: !!entry.modelData.checked
                    anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter }
                    name: "check"; size: 14; color: theme.accent
                }
                HoverHandler { id: hov; cursorShape: Qt.PointingHandCursor }
                TapHandler {
                    onTapped: { menu.close(); menu.picked(entry.modelData.id) }
                }
            }
        }
    }
}
