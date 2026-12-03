import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../../settings_panel/qml" as Shared

// Animated confirm / info dialog.  ask(title, message, yesText, onYes) / inform(title, message)
Popup {
    id: dlg
    property string title: ""
    property string message: ""
    property string yesText: "OK"
    property bool infoOnly: true
    property var onYes: null

    function ask(t, m, yes, cb) { title = t; message = m; yesText = yes; infoOnly = false; onYes = cb; open() }
    function inform(t, m) { title = t; message = m; yesText = "Got it"; infoOnly = true; onYes = null; open() }

    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(420, parent ? parent.width - 40 : 420)
    modal: true
    dim: true
    padding: 24
    transformOrigin: Item.Center
    Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.5) }

    enter: Transition {
        ParallelAnimation {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 160 }
            NumberAnimation { property: "scale"; from: 0.94; to: 1; duration: 240; easing.type: Easing.OutBack; easing.overshoot: 1.1 }
        }
    }
    exit: Transition {
        ParallelAnimation {
            NumberAnimation { property: "opacity"; to: 0; duration: 130 }
            NumberAnimation { property: "scale"; to: 0.97; duration: 130 }
        }
    }
    background: Rectangle { radius: 16; color: chat.sidebar; border.color: chat.border }

    contentItem: ColumnLayout {
        spacing: 10
        Text {
            text: dlg.title
            color: chat.text
            font.pixelSize: 18
            font.bold: true
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
        }
        Text {
            text: dlg.message
            color: chat.secondary
            font.pixelSize: 13
            lineHeight: 1.25
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
        }
        RowLayout {
            Layout.topMargin: 12
            spacing: 9
            Item { Layout.fillWidth: true }
            Shared.FButton {
                objectName: "dialogCancel"
                text: "Cancel"
                visible: !dlg.infoOnly
                onClicked: dlg.close()
            }
            Shared.FButton {
                objectName: "dialogYes"
                text: dlg.yesText
                variant: dlg.infoOnly ? "default" : "primary"
                onClicked: {
                    const cb = dlg.onYes
                    dlg.close()
                    if (cb) cb()
                }
            }
        }
    }
}
