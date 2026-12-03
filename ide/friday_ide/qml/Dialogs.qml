import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Dialogs

// In-window dialogs the controller asks for (IDEApp._ask): message,
// prompt, confirm, unsaved-changes, plus the native file pickers. Each
// answers through ide.dialogResult(kind, value).
Item {
    id: dlg
    property string kind: ""
    property var payload: ({})
    property int choiceIndex: -1
    property string fieldError: ""
    z: 200

    function open(k, p) {
        if (k === "openFile") { fileDialog.fileMode = p.multi ? FileDialog.OpenFiles : FileDialog.OpenFile; fileDialog.kind = k; fileDialog.currentFolder = toUrl(p.folder); fileDialog.open(); return }
        if (k === "saveFile") {
            fileDialog.fileMode = FileDialog.SaveFile; fileDialog.kind = k
            fileDialog.currentFolder = toUrl(p.folder)
            fileDialog.selectedFile = toUrl(p.folder + "/" + (p.name || ""))
            fileDialog.open(); return
        }
        if (k === "openFolder") { folderDialog.kind = k; folderDialog.currentFolder = toUrl(p.folder); folderDialog.open(); return }
        if (k === "tasks") { tasksPopup.open(); return }
        if (k === "shortcuts") { shortcutsPopup.open(); return }
        if (popup.opened) answer(null)           // replace whatever was showing
        kind = k
        payload = p || {}
        field.text = payload.text || ""
        area.text = payload.text || ""
        fieldError = ""
        choiceIndex = payload.selected === undefined ? -1 : payload.selected
        popup.open()
        if (k === "prompt") {
            if (payload.multiline) area.forceActiveFocus()
            else {
                field.forceActiveFocus()
                // file names: select just the stem so typing keeps the extension
                const t = field.text, dot = t.lastIndexOf(".")
                if (payload.fileName && dot > 0) field.select(0, dot)
                else field.selectAll()
            }
        }
    }
    function toUrl(path) {
        if (!path) return ""
        let s = String(path).replace(/\\/g, "/")
        return s.startsWith("/") ? "file://" + s : "file:///" + s
    }
    function toPath(url) {
        let s = decodeURIComponent(String(url).replace(/^file:\/\//, ""))
        if (/^\/[A-Za-z]:/.test(s)) s = s.substring(1)     // Windows drive
        return s
    }
    // A file-name prompt stays open (with an inline reason) until the name is valid.
    function nameProblem(t) {
        const s = String(t).trim()
        if (s === "") return "A name is required."
        if (s === "." || s === "..") return "That name isn't valid."
        if (/[<>:"|?*\x00]/.test(s)) return "Names can't contain < > : \" | ? *"
        return ""
    }
    function submitPrompt() {
        const t = payload.multiline ? area.text : field.text
        if (payload.fileName) {
            const why = nameProblem(t)
            if (why !== "") { fieldError = why; field.forceActiveFocus(); return }
        }
        answer(t)
    }
    function answer(value) {
        const k = kind
        kind = ""
        popup.close()
        ide.dialogResult(k, value)
    }

    FileDialog {
        id: fileDialog
        property string kind: ""
        onAccepted: ide.dialogResult(kind, fileMode === FileDialog.OpenFiles
                                         ? selectedFiles.map(u => dlg.toPath(u)) : dlg.toPath(selectedFile))
        onRejected: ide.dialogResult(kind, null)
    }
    FolderDialog {
        id: folderDialog
        property string kind: ""
        onAccepted: ide.dialogResult(kind, dlg.toPath(selectedFolder))
        onRejected: ide.dialogResult(kind, null)
    }

    Popup {
        id: popup
        objectName: "idePopup"
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 440
        modal: true
        focus: true
        padding: 20
        closePolicy: Popup.CloseOnEscape
        onClosed: if (dlg.kind !== "") { const k = dlg.kind; dlg.kind = ""; ide.dialogResult(k, null) }
        Overlay.modal: Rectangle { color: "#000000"; opacity: 0.35 }
        background: Rectangle { radius: 12; color: ide.colors.panel; border.color: ide.colors.border }
        enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 120 } }

        contentItem: ColumnLayout {
            spacing: 14
            Text {
                Layout.fillWidth: true
                text: dlg.kind === "unsaved" ? "Unsaved changes" : (dlg.payload.title || "")
                color: dlg.payload.level === "error" ? ide.colors.danger : ide.colors.fg_bright
                font.pixelSize: 15
                font.bold: true
                wrapMode: Text.WordWrap
            }
            Text {
                Layout.fillWidth: true
                visible: text !== ""
                text: dlg.kind === "unsaved"
                      ? "Do you want to save the changes to " + (dlg.payload.names || []).join(", ") + "?\nYour changes will be lost if you don't save them."
                      : dlg.kind === "prompt" || dlg.kind === "choice" ? (dlg.payload.label || "") : (dlg.payload.text || "")
                color: ide.colors.fg_dim
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }
            TextField {
                id: field
                objectName: "promptField"
                Layout.fillWidth: true
                visible: dlg.kind === "prompt" && !dlg.payload.multiline
                color: ide.colors.fg
                font.pixelSize: 13
                selectByMouse: true
                background: Rectangle { radius: 10; color: ide.colors.input; border.color: field.activeFocus ? ide.colors.accent : ide.colors.border }
                onAccepted: dlg.submitPrompt()
                onTextEdited: dlg.fieldError = ""
            }
            Text {
                objectName: "promptError"
                Layout.fillWidth: true
                visible: dlg.kind === "prompt" && dlg.fieldError !== ""
                text: dlg.fieldError
                color: ide.colors.danger
                font.pixelSize: 11
                wrapMode: Text.WordWrap
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.preferredHeight: 140
                visible: dlg.kind === "prompt" && !!dlg.payload.multiline
                TextArea {
                    id: area
                    color: ide.colors.fg
                    font.pixelSize: 12
                    wrapMode: TextEdit.Wrap
                    selectByMouse: true
                    background: Rectangle { radius: 10; color: ide.colors.input; border.color: area.activeFocus ? ide.colors.accent : ide.colors.border }
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                visible: dlg.kind === "choice"
                spacing: 4
                Repeater {
                    model: dlg.kind === "choice" ? (dlg.payload.options || []) : []
                    delegate: Rectangle {
                        required property int index
                        required property var modelData
                        Layout.fillWidth: true
                        height: 32
                        radius: 6
                        color: index === dlg.choiceIndex ? ide.colors.list_sel : (ch.hovered ? ide.colors.hover : "transparent")
                        border.color: index === dlg.choiceIndex ? ide.colors.accent : ide.colors.border_soft
                        Row {
                            anchors.verticalCenter: parent.verticalCenter
                            x: 10
                            spacing: 8
                            Rectangle {
                                width: 12; height: 12; radius: 6
                                anchors.verticalCenter: parent.verticalCenter
                                color: "transparent"; border.color: ide.colors.fg_dim
                                Rectangle { anchors.centerIn: parent; width: 6; height: 6; radius: 3; color: ide.colors.accent; visible: index === dlg.choiceIndex }
                            }
                            Text { text: String(modelData); color: ide.colors.fg; font.pixelSize: 12; anchors.verticalCenter: parent.verticalCenter }
                        }
                        HoverHandler { id: ch }
                        TapHandler { onTapped: dlg.choiceIndex = index; onDoubleTapped: dlg.answer(index) }
                    }
                }
            }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                spacing: 8
                FlatButton {
                    text: "Cancel"
                    visible: dlg.kind !== "message"
                    onClicked: dlg.answer(null)
                }
                FlatButton {
                    text: "Don't Save"
                    visible: dlg.kind === "unsaved"
                    onClicked: dlg.answer("discard")
                }
                FlatButton {
                    primary: true
                    danger: false
                    text: dlg.kind === "unsaved" ? "Save" : dlg.kind === "message" ? "OK"
                          : (dlg.payload.accept || "OK")
                    enabled: dlg.kind !== "choice" || dlg.choiceIndex >= 0
                    onClicked: dlg.kind === "prompt" ? dlg.submitPrompt()
                               : dlg.answer(dlg.kind === "unsaved" ? "save"
                                            : dlg.kind === "choice" ? dlg.choiceIndex : true)
                }
            }
        }
    }

    QuickOpen { }

    // ---- Run > Tasks… ----------------------------------------------------
    Popup {
        id: tasksPopup
        objectName: "tasksPopup"
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 620
        modal: true
        focus: true
        padding: 16
        property bool answered: false
        onOpened: { answered = false; taskList.currentIndex = 0; taskList.forceActiveFocus() }
        onClosed: if (!answered) ide.dialogResult("tasks", -1)
        function go(i) { answered = true; close(); ide.dialogResult("tasks", i) }
        Overlay.modal: Rectangle { color: "#000000"; opacity: 0.35 }
        background: Rectangle { radius: 12; color: ide.colors.panel; border.color: ide.colors.border }
        contentItem: ColumnLayout {
            spacing: 10
            Text { text: "Run Task"; color: ide.colors.fg_bright; font.pixelSize: 15; font.bold: true }
            Text { text: "Tasks detected in " + ide.state.workspaceName; color: ide.colors.fg_dim; font.pixelSize: 12 }
            ListView {
                id: taskList
                Layout.fillWidth: true
                Layout.preferredHeight: Math.max(40, Math.min(contentHeight, 320))
                clip: true
                model: tasksModel
                keyNavigationEnabled: true
                Keys.onReturnPressed: tasksPopup.go(currentIndex)
                delegate: Rectangle {
                    required property int index
                    required property string label
                    required property string cmd
                    required property string kind
                    width: taskList.width
                    height: 30
                    radius: 8
                    color: index === taskList.currentIndex ? ide.colors.list_sel : "transparent"
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 10
                        anchors.rightMargin: 10
                        spacing: 8
                        Icon { Layout.preferredWidth: 14; Layout.preferredHeight: 14; name: kind === "build" ? "settings" : kind === "test" ? "check" : kind === "browser" ? "globe" : "run"; color: ide.colors.fg_dim }
                        Text { text: label; color: ide.colors.fg; font.pixelSize: 12 }
                        Text { Layout.fillWidth: true; text: cmd; color: ide.colors.fg_faint; font.pixelSize: 11; font.family: ide.state.monoFamily; elide: Text.ElideMiddle }
                    }
                    TapHandler { onTapped: taskList.currentIndex = index; onDoubleTapped: tasksPopup.go(index) }
                }
                Text { anchors.centerIn: parent; visible: taskList.count === 0; text: "No tasks detected in this workspace"; color: ide.colors.fg_faint; font.pixelSize: 12 }
            }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                FlatButton { text: "Cancel"; onClicked: tasksPopup.close() }
                FlatButton { text: "Run"; primary: true; enabled: taskList.count > 0; onClicked: tasksPopup.go(taskList.currentIndex) }
            }
        }
    }

    // ---- Help > Keyboard Shortcuts -------------------------------------
    Popup {
        id: shortcutsPopup
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 500
        modal: true
        padding: 18
        Overlay.modal: Rectangle { color: "#000000"; opacity: 0.35 }
        background: Rectangle { radius: 12; color: ide.colors.panel; border.color: ide.colors.border }
        contentItem: ColumnLayout {
            spacing: 6
            Text { text: "Keyboard Shortcuts"; color: ide.colors.fg_bright; font.pixelSize: 15; font.bold: true; Layout.bottomMargin: 6 }
            Repeater {
                model: shortcutsModel
                delegate: RowLayout {
                    required property string keys
                    required property string label
                    Layout.fillWidth: true
                    Text { Layout.preferredWidth: 190; text: keys; color: ide.colors.accent; font.family: ide.state.monoFamily; font.pixelSize: 11 }
                    Text { Layout.fillWidth: true; text: label; color: ide.colors.fg; font.pixelSize: 12 }
                }
            }
            FlatButton { Layout.alignment: Qt.AlignRight; Layout.topMargin: 8; text: "Close"; onClicked: shortcutsPopup.close() }
        }
    }
}
