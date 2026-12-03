import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// The message box: attached files/images, a growing text area and the
// toolbar (attach, mic, speaker, send). Enter sends, Shift+Enter adds a
// line, Ctrl+V pastes copied files or screenshots as attachments.
Rectangle {
    id: comp
    objectName: "composer"
    property alias text: input.text
    property alias input: input
    readonly property bool hasReadyFiles: {
        for (let i = 0; i < backend.attachments.length; ++i)
            if (backend.attachments[i].state === "ready") return true
        return false
    }
    readonly property bool canSend: (input.text.trim().length > 0 || hasReadyFiles)
                                    && !backend.pending && !backend.attachmentsBusy
    signal sendRequested()
    signal attachRequested()

    function focusInput() { input.forceActiveFocus() }
    function replaceText(t) {
        input.text = t
        input.cursorPosition = input.length
        input.forceActiveFocus()
    }

    implicitHeight: col.implicitHeight + 20
    radius: 17
    color: chat.input
    border.color: input.activeFocus ? chat.focus : chat.border
    Behavior on border.color { ColorAnimation { duration: 180 } }
    Behavior on implicitHeight { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }

    ColumnLayout {
        id: col
        anchors { left: parent.left; right: parent.right; top: parent.top; topMargin: 12; leftMargin: 14; rightMargin: 12 }
        spacing: 6

        // attached files and images
        Flow {
            id: chips
            objectName: "attachmentChips"
            Layout.fillWidth: true
            Layout.topMargin: 2
            Layout.bottomMargin: 2
            spacing: 8
            visible: backend.attachments.length > 0
            Repeater {
                model: backend.attachments
                delegate: AttachmentTile {
                    required property var modelData
                    fileId: modelData.id
                    name: modelData.name
                    kind: modelData.kind
                    summary: modelData.summary
                    thumb: modelData.thumb
                    note: modelData.note
                    state_: modelData.state
                    removable: true
                    maxWidth: Math.min(260, chips.width)
                    onRemoveRequested: backend.removeAttachment(fileId)
                }
            }
        }

        Flickable {
            id: flick
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(Math.max(input.implicitHeight, 26), 190)
            Behavior on Layout.preferredHeight { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
            clip: true
            contentWidth: width
            contentHeight: input.implicitHeight
            boundsBehavior: Flickable.StopAtBounds
            interactive: contentHeight > height

            TextArea.flickable: TextArea {
                id: input
                objectName: "messageInput"
                placeholderText: "Write a message\u2026"
                placeholderTextColor: chat.muted
                color: chat.text
                selectionColor: chat.border
                selectedTextColor: chat.text
                font.pixelSize: 14
                wrapMode: TextArea.Wrap
                selectByMouse: true
                leftPadding: 2; rightPadding: 2; topPadding: 2; bottomPadding: 2
                background: null
                Keys.onPressed: (event) => {
                    if (event.matches(StandardKey.Paste) && backend.pasteFromClipboard()) {
                        event.accepted = true      // files / an image were attached
                        return
                    }
                    if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter)
                            && !(event.modifiers & Qt.ShiftModifier)) {
                        event.accepted = true
                        comp.sendRequested()
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 2
            IconButton {
                objectName: "attachButton"
                iconName: "clip"; iconSize: 17
                tip: "Attach files or images (or drop / paste)"
                onClicked: comp.attachRequested()
            }
            Item { Layout.fillWidth: true }
            IconButton {
                objectName: "micButton"
                iconName: "mic"; iconSize: 17
                tip: "Voice input \u00b7 not connected to this panel"
                onClicked: backend.voiceUnavailable()
            }
            Item { width: 6 }
            Rectangle {
                id: sendBtn
                objectName: "sendButton"
                // While Friday is answering the arrow becomes a Stop button.
                readonly property bool stopMode: backend.pending
                readonly property bool live: comp.canSend || stopMode
                width: 36; height: 36; radius: 11
                color: !live ? chat.surface : sendHover.hovered ? chat.accent_hover : chat.accent
                border.color: live ? "transparent" : chat.border_soft
                scale: sendTap.pressed && live ? 0.9 : 1
                Behavior on color { ColorAnimation { duration: 180 } }
                Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
                Icon {
                    id: sendIcon
                    anchors.centerIn: parent
                    name: "arrow_up"; size: 18
                    color: sendBtn.live ? chat.accent_text : chat.muted
                    opacity: sendBtn.stopMode ? 0 : 1
                    rotation: sendBtn.stopMode ? 90 : 0
                    Behavior on color { ColorAnimation { duration: 180 } }
                    Behavior on opacity { NumberAnimation { duration: 160 } }
                    Behavior on rotation { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                }
                Icon {
                    objectName: "stopIcon"
                    anchors.centerIn: parent
                    name: "stop"; size: 22
                    color: chat.accent_text
                    opacity: sendBtn.stopMode ? 1 : 0
                    scale: sendBtn.stopMode ? 1 : 0.5
                    Behavior on opacity { NumberAnimation { duration: 160 } }
                    Behavior on scale { NumberAnimation { duration: 220; easing.type: Easing.OutBack } }
                }
                HoverHandler { id: sendHover; cursorShape: sendBtn.live ? Qt.PointingHandCursor : Qt.ArrowCursor }
                TapHandler {
                    id: sendTap
                    onTapped: {
                        if (sendBtn.stopMode) backend.stopReply()
                        else if (sendBtn.live) comp.sendRequested()
                    }
                }
                ToolTip.visible: sendHover.hovered
                ToolTip.delay: 550
                ToolTip.text: sendBtn.stopMode ? "Stop response \u00b7 Esc"
                            : backend.attachmentsBusy ? "Reading your files\u2026"
                            : "Send message \u00b7 Enter"
            }
        }
    }
}
