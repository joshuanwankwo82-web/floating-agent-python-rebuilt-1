import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Ctrl+P files · ">" commands · ":" go to line.
Popup {
    id: qo
    objectName: "quickOpen"
    parent: Overlay.overlay
    x: Math.round((parent.width - width) / 2)
    y: 52
    width: Math.min(620, parent.width - 80)
    padding: 6
    modal: false
    focus: true
    visible: ide.state.quickOpen
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    onClosed: if (ide.state.quickOpen) ide.call("quick_close", [])
    onOpened: { field.text = ide.state.quickText; field.forceActiveFocus(); list.currentIndex = 0 }
    background: Rectangle { radius: 12; color: ide.colors.panel; border.color: ide.colors.border }

    contentItem: ColumnLayout {
        spacing: 4
        TextField {
            id: field
            objectName: "quickField"
            Layout.fillWidth: true
            color: ide.colors.fg
            font.pixelSize: 13
            placeholderText: "Search files by name (> for commands, : to go to a line)"
            placeholderTextColor: ide.colors.fg_faint
            selectByMouse: true
            background: Rectangle { radius: 10; color: ide.colors.input; border.color: ide.colors.accent }
            onTextEdited: { ide.call("quick_filter", [text]); list.currentIndex = 0 }
            // the modal popup blocks window shortcuts: handle its own toggle keys
            Keys.onPressed: (event) => {
                if (event.key === Qt.Key_P && (event.modifiers & Qt.ControlModifier)) {
                    ide.call("quick_open", [(event.modifiers & Qt.ShiftModifier) ? ">" : ""])
                    if (ide.state.quickOpen) { field.text = ide.state.quickText; list.currentIndex = 0 }
                    event.accepted = true
                }
            }
            Keys.onDownPressed: list.currentIndex = Math.min(list.count - 1, list.currentIndex + 1)
            Keys.onUpPressed: list.currentIndex = Math.max(0, list.currentIndex - 1)
            onAccepted: ide.call("quick_accept", [list.currentIndex])
        }
        ListView {
            id: list
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(contentHeight, 380)
            clip: true
            model: quickModel
            highlightMoveDuration: 0
            delegate: Rectangle {
                id: qr
                required property int index
                required property string kind
                required property string label
                required property string detail
                width: list.width
                height: 28
                radius: 8
                color: index === list.currentIndex ? ide.colors.list_sel : (qh.hovered ? ide.colors.hover : "transparent")
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 10
                    anchors.rightMargin: 10
                    spacing: 8
                    Icon {
                        Layout.preferredWidth: 14; Layout.preferredHeight: 14
                        name: qr.kind === "cmd" ? "chevron-right" : qr.kind === "line" ? "more" : "files"
                        color: ide.colors.fg_dim
                    }
                    Text { text: qr.label; color: ide.colors.fg; font.pixelSize: 12; elide: Text.ElideRight; Layout.maximumWidth: list.width * 0.6 }
                    Text { Layout.fillWidth: true; text: qr.detail; color: ide.colors.fg_faint; font.pixelSize: 11; elide: Text.ElideLeft
                           horizontalAlignment: qr.kind === "cmd" ? Text.AlignRight : Text.AlignLeft }
                }
                HoverHandler { id: qh }
                TapHandler { onTapped: ide.call("quick_accept", [qr.index]) }
            }
        }
        Text {
            visible: list.count === 0
            Layout.margins: 8
            text: "No matching results"
            color: ide.colors.fg_faint
            font.pixelSize: 12
        }
    }
}
