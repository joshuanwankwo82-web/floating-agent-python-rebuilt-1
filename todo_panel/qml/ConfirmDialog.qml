import QtQuick
import QtQuick.Controls.Basic

// Modal confirm / ask-for-a-name dialog.
//   ask(title, message, okLabel, danger, okCb)
//   prompt(title, message, initial, okLabel, okCb(text) -> "" or error)
Popup {
    id: dlg
    property string title: ""
    property string message: ""
    property string okLabel: "OK"
    property bool danger: false
    property bool withInput: false
    property string error: ""
    property var okCb: null

    objectName: "confirmDialog"
    anchors.centerIn: Overlay.overlay
    width: 360
    modal: true
    focus: true
    padding: 20
    closePolicy: Popup.CloseOnEscape

    function ask(t, m, ok, isDanger, cb) {
        title = t; message = m; okLabel = ok || "OK"; danger = !!isDanger
        withInput = false; error = ""; okCb = cb; open()
    }
    function prompt(t, m, initial, ok, cb) {
        title = t; message = m; okLabel = ok || "Save"; danger = false
        withInput = true; error = ""; okCb = cb
        field.text = initial || ""
        open()
        field.forceActiveFocus(); field.selectAll()
    }
    function accept() {
        if (withInput) {
            var err = okCb ? okCb(field.text) : ""
            if (err && err.length) { error = err; return }
        } else if (okCb) {
            okCb()
        }
        close()
    }

    Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.35) }
    enter: Transition {
        ParallelAnimation {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 150 }
            NumberAnimation { property: "scale"; from: 0.95; to: 1; duration: 180; easing.type: Easing.OutCubic }
        }
    }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 110 } }

    background: Rectangle { radius: 12; color: theme.panel; border.color: theme.border }

    contentItem: Column {
        spacing: 12
        focus: true
        Keys.onReturnPressed: if (!dlg.withInput) dlg.accept()
        Keys.onEnterPressed: if (!dlg.withInput) dlg.accept()
        Text {
            text: dlg.title
            color: theme.fg_bright
            font.pixelSize: 15
            font.bold: true
            width: parent.width
            wrapMode: Text.WordWrap
        }
        Text {
            visible: dlg.message.length > 0
            text: dlg.message
            color: theme.fg_dim
            font.pixelSize: 13
            width: parent.width
            wrapMode: Text.WordWrap
        }
        TextField {
            id: field
            objectName: "confirmField"
            visible: dlg.withInput
            width: parent.width
            color: theme.fg
            font.pixelSize: 13
            selectByMouse: true
            maximumLength: 40
            background: Rectangle {
                radius: 8; color: theme.input
                border.color: field.activeFocus ? theme.accent : theme.border
            }
            Keys.onReturnPressed: dlg.accept()
            Keys.onEnterPressed: dlg.accept()
            onTextChanged: dlg.error = ""
        }
        Text {
            visible: dlg.error.length > 0
            text: dlg.error
            color: theme.danger
            font.pixelSize: 12
        }
        Row {
            anchors.right: parent.right
            spacing: 8
            DialogButton { label: "Cancel"; onClicked: dlg.close() }
            DialogButton {
                objectName: "confirmOk"
                label: dlg.okLabel; primary: true; danger: dlg.danger
                onClicked: dlg.accept()
            }
        }
    }



    component DialogButton: Rectangle {
        id: b
        property string label
        property bool primary: false
        property bool danger: false
        signal clicked()
        width: lbl.implicitWidth + 28; height: 32; radius: 8
        color: primary ? (danger ? theme.danger : theme.accent)
             : bh.hovered ? theme.hover : "transparent"
        border.color: primary ? "transparent" : theme.border
        opacity: bh.hovered && primary ? 0.9 : 1
        scale: bt.pressed ? 0.96 : 1
        Behavior on scale { NumberAnimation { duration: 90 } }
        Text {
            id: lbl
            anchors.centerIn: parent
            text: b.label
            color: b.primary ? theme.editor : theme.fg
            font.pixelSize: 13
            font.bold: true
        }
        HoverHandler { id: bh; cursorShape: Qt.PointingHandCursor }
        TapHandler { id: bt; onTapped: b.clicked() }
    }
}
