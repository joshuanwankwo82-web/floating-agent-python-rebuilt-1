import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Ctrl+F / Ctrl+H overlay at the editor's top-right.
Rectangle {
    id: fb
    objectName: "findBar"
    visible: ide.state.findVisible
    width: 430
    height: col.implicitHeight + 12
    radius: 12
    color: ide.colors.panel
    border.color: ide.colors.border
    z: 20
    Connections {
        target: ide
        function onEditorCommand(name, args) {
            if (name === "focusFind") { findField.text = args[0] || ""; findField.forceActiveFocus(); findField.selectAll() }
        }
    }
    Connections {
        target: ide
        function onStateChanged() { if (findField.text !== ide.state.findText) findField.text = ide.state.findText }
    }
    component Toggle: Rectangle {
        property string label
        property bool on
        signal toggled()
        width: 24; height: 22; radius: 6
        color: on ? ide.colors.list_sel : (th.hovered ? ide.colors.hover : "transparent")
        border.color: on ? ide.colors.accent : "transparent"
        Text { anchors.centerIn: parent; text: parent.label; color: ide.colors.fg_dim; font.pixelSize: 11; font.bold: true }
        HoverHandler { id: th }
        TapHandler { onTapped: parent.toggled() }
    }
    ColumnLayout {
        id: col
        anchors.fill: parent
        anchors.margins: 6
        spacing: 4
        RowLayout {
            spacing: 3
            IconButton {
                icon: ide.state.findReplace ? "chevron-down" : "chevron-right"
                width: 20; height: 22; iconSize: 12
                onClicked: ide.call("show_find", [!ide.state.findReplace])
            }
            TextField {
                id: findField
                objectName: "findField"
                Layout.fillWidth: true
                implicitHeight: 24
                color: ide.colors.fg
                font.pixelSize: 12
                placeholderText: "Find"
                placeholderTextColor: ide.colors.fg_faint
                background: Rectangle { radius: 8; color: ide.colors.input; border.color: findField.activeFocus ? ide.colors.accent : ide.colors.border_soft }
                onTextEdited: ide.call("find_update", [text, true])
                onAccepted: ide.call("find_next", [1])
                Keys.onPressed: (e) => {
                    if (e.key === Qt.Key_Escape) { ide.call("hide_find", []); e.accepted = true }
                    else if ((e.key === Qt.Key_Return || e.key === Qt.Key_Enter) && (e.modifiers & Qt.ShiftModifier)) { ide.call("find_next", [-1]); e.accepted = true }
                }
            }
            Toggle { label: "Aa"; on: ide.state.findCase; onToggled: ide.call("set_find_option", ["findCase", !on]) }
            Toggle { label: "ab"; on: ide.state.findWhole; onToggled: ide.call("set_find_option", ["findWhole", !on]) }
            Toggle { label: ".*"; on: ide.state.findRegex; onToggled: ide.call("set_find_option", ["findRegex", !on]) }
            Text {
                Layout.preferredWidth: 64
                horizontalAlignment: Text.AlignHCenter
                text: findField.text === "" ? "" : ide.state.findCount === 0 ? "No results" : ide.state.findIndex + " of " + ide.state.findCount
                color: ide.state.findCount === 0 && findField.text !== "" ? ide.colors.danger : ide.colors.fg_dim
                font.pixelSize: 11
            }
            IconButton { icon: "chevron-up"; width: 22; height: 22; iconSize: 12; tip: "Previous (Shift+Enter)"; onClicked: ide.call("find_next", [-1]) }
            IconButton { icon: "chevron-down"; width: 22; height: 22; iconSize: 12; tip: "Next (Enter)"; onClicked: ide.call("find_next", [1]) }
            IconButton { icon: "close"; width: 22; height: 22; iconSize: 11; onClicked: ide.call("hide_find", []) }
        }
        RowLayout {
            visible: ide.state.findReplace
            spacing: 3
            Item { width: 20 }
            TextField {
                id: replaceField
                objectName: "replaceField"
                Layout.fillWidth: true
                implicitHeight: 24
                color: ide.colors.fg
                font.pixelSize: 12
                placeholderText: "Replace"
                placeholderTextColor: ide.colors.fg_faint
                background: Rectangle { radius: 8; color: ide.colors.input; border.color: replaceField.activeFocus ? ide.colors.accent : ide.colors.border_soft }
                onAccepted: ide.call("replace_one", [text])
                Keys.onEscapePressed: ide.call("hide_find", [])
            }
            FlatButton { text: "Replace"; implicitHeight: 24; onClicked: ide.call("replace_one", [replaceField.text]) }
            FlatButton { text: "All"; implicitHeight: 24; onClicked: ide.call("replace_all_in_editor", [replaceField.text]) }
        }
    }
}
