import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// One transcript row: the user's bubble (right) or Friday's reply (left,
// Markdown, selectable). Right-click either one for its options (Copy, ...).
Item {
    id: msg
    required property int index
    required property string sender
    required property string content
    required property var attachments
    required property var files
    required property string time
    required property bool isLast
    required property string html
    property real columnWidth: width
    // right-click: Main.qml opens the message menu at (sceneX, sceneY)
    signal contextRequested(var info)

    function requestMenu(area, mx, my) {
        const p = area.mapToItem(null, mx, my)
        let generated = null
        for (let i = 0; i < files.length; ++i)
            if ((files[i].origin || "") === "generated" && (files[i].kind || "") === "image") {
                generated = files[i]
                break
            }
        msg.contextRequested({
            index: msg.index, sender: msg.sender, content: msg.content,
            selected: mine ? "" : reply.selectedText, isLast: msg.isLast,
            sceneX: p.x, sceneY: p.y,
            imagePath: generated ? (generated.path || "") : "",
            imagePrompt: generated ? (generated.prompt || "") : ""
        })
    }

    readonly property bool mine: sender === "user"
    // a rough width for the bubble when it carries files
    readonly property real filesWidth: {
        let w = 0
        for (let i = 0; i < files.length; ++i)
            w += (files[i].kind === "image" && files[i].thumb ? 64 : 236) + 8
        return Math.min(w - 8, 3 * 244)
    }
    width: ListView.view ? ListView.view.width : 600
    height: (mine ? userCol.height : replyRow.height) + 24

    // -- the user's message ---------------------------------------------
    Column {
        id: userCol
        visible: msg.mine
        anchors.right: column.right
        width: Math.min(column.width * 0.78,
                        Math.max(bubbleText.implicitWidth + 32, msg.files.length ? msg.filesWidth + 32 : 0, 60))
        spacing: 6
        Text {
            anchors.right: parent.right
            text: "You" + (msg.time.length ? "  \u00b7  " + msg.time : "")
            color: chat.muted
            font.pixelSize: 10
        }
        Rectangle {
            id: bubble
            width: parent.width
            height: bubbleCol.implicitHeight + 22
            radius: 15
            color: chat.bubble
            border.color: chat.border
            Column {
                id: bubbleCol
                anchors { left: parent.left; right: parent.right; top: parent.top; margins: 11; leftMargin: 16; rightMargin: 16 }
                spacing: 8
                Text {
                    id: bubbleText
                    width: parent.width
                    visible: msg.content.length > 0
                    text: msg.content
                    textFormat: Text.PlainText
                    color: chat.text
                    font.pixelSize: 14
                    lineHeight: 1.2
                    wrapMode: Text.Wrap
                }
                Flow {
                    id: chips
                    objectName: "messageFiles"
                    width: parent.width
                    spacing: 8
                    visible: msg.files.length > 0
                    Repeater {
                        model: msg.files
                        delegate: AttachmentTile {
                            required property var modelData
                            fileId: modelData.id || ""
                            name: modelData.name || ""
                            kind: modelData.kind || "file"
                            summary: modelData.summary || ""
                            thumb: modelData.thumb || ""
                            path: modelData.path || ""
                            note: modelData.note || ""
                            maxWidth: Math.min(280, chips.width)
                            onOpenRequested: backend.openFile(path)
                        }
                    }
                }
            }
        }
    }

    // -- Friday's reply ------------------------------------------------------
    RowLayout {
        id: replyRow
        visible: !msg.mine
        anchors { left: column.left; right: column.right }
        spacing: 12
        Rectangle {
            Layout.alignment: Qt.AlignTop
            Layout.topMargin: 1
            width: 30; height: 30; radius: 10
            color: chat.surface
            border.color: chat.border_soft
            Icon { anchors.centerIn: parent; name: "spark"; size: 16; color: chat.accent }
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 6
            Text {
                text: "Friday" + (msg.time.length ? "  \u00b7  " + msg.time : "")
                color: chat.secondary
                font.pixelSize: 11
                font.bold: true
            }
            TextEdit {
                id: reply
                objectName: "replyText"
                Layout.fillWidth: true
                text: msg.html
                textFormat: TextEdit.RichText
                readOnly: true
                selectByMouse: true
                wrapMode: TextEdit.Wrap
                color: chat.body
                selectionColor: chat.border
                selectedTextColor: chat.text
                font.pixelSize: 14
                onLinkActivated: (link) => backend.openLink(link)
                HoverHandler { cursorShape: reply.hoveredLink.length ? Qt.PointingHandCursor : Qt.IBeamCursor }
            }
            // pictures the Image Generation engine made for this reply
            // (and any other files a reply carries)
            Flow {
                id: replyFiles
                objectName: "replyFiles"
                Layout.fillWidth: true
                Layout.topMargin: 4
                spacing: 10
                visible: !msg.mine && msg.files.length > 0
                Repeater {
                    model: msg.mine ? [] : msg.files
                    delegate: Item {
                        id: fileSlot
                        required property var modelData
                        readonly property bool generated: (modelData.origin || "") === "generated"
                                                          && (modelData.kind || "") === "image"
                        width: generated ? (genLoader.item ? genLoader.item.width : 0) : fileTile.width
                        height: generated ? (genLoader.item ? genLoader.item.height : 0) : fileTile.height
                        Loader {
                            id: genLoader
                            active: fileSlot.generated
                            sourceComponent: GeneratedImage {
                                path: fileSlot.modelData.path || ""
                                url: fileSlot.modelData.url || ""
                                thumb: fileSlot.modelData.thumb || ""
                                prompt: fileSlot.modelData.prompt || ""
                                engine: fileSlot.modelData.engine || ""
                                name: fileSlot.modelData.name || ""
                                fileMissing: fileSlot.modelData.missing === true
                                maxWidth: Math.min(460, replyFiles.width)
                                onOpenRequested: backend.openFile(path)
                                onRevealRequested: backend.revealFile(path)
                                onCopyPromptRequested: backend.copyPrompt(prompt)
                            }
                        }
                        AttachmentTile {
                            id: fileTile
                            visible: !fileSlot.generated
                            fileId: fileSlot.modelData.id || ""
                            name: fileSlot.modelData.name || ""
                            kind: fileSlot.modelData.kind || "file"
                            summary: fileSlot.modelData.summary || ""
                            thumb: fileSlot.modelData.thumb || ""
                            path: fileSlot.modelData.path || ""
                            note: fileSlot.modelData.note || ""
                            maxWidth: Math.min(280, replyFiles.width)
                            onOpenRequested: backend.openFile(path)
                        }
                    }
                }
            }
            // Read aloud: the speaker under Friday's latest reply (earlier
            // replies offer "Read aloud" in their right-click menu).
            Rectangle {
                id: speakBtn
                objectName: "speakButton"
                readonly property bool speaking: backend.speakingIndex === msg.index
                visible: !msg.mine && msg.isLast
                Layout.topMargin: 2
                width: 30; height: 26; radius: 8
                color: speaking ? Qt.rgba(chat.accent.r, chat.accent.g, chat.accent.b, 0.14)
                     : speakHover.hovered ? chat.surface : "transparent"
                border.color: speaking ? Qt.rgba(chat.accent.r, chat.accent.g, chat.accent.b, 0.35) : "transparent"
                scale: speakTap.pressed ? 0.9 : 1
                Behavior on color { ColorAnimation { duration: 140 } }
                Behavior on scale { NumberAnimation { duration: 110 } }
                Icon {
                    id: speakIcon
                    anchors.centerIn: parent
                    name: speakBtn.speaking ? "stop" : "speaker"
                    size: 15
                    color: speakBtn.speaking ? chat.accent : speakHover.hovered ? chat.body : chat.muted
                    Behavior on color { ColorAnimation { duration: 140 } }
                    SequentialAnimation on opacity {
                        running: speakBtn.speaking
                        loops: Animation.Infinite
                        NumberAnimation { from: 1; to: 0.45; duration: 650; easing.type: Easing.InOutSine }
                        NumberAnimation { from: 0.45; to: 1; duration: 650; easing.type: Easing.InOutSine }
                        onRunningChanged: if (!running) speakIcon.opacity = 1
                    }
                }
                HoverHandler { id: speakHover; cursorShape: Qt.PointingHandCursor }
                TapHandler { id: speakTap; onTapped: backend.speakMessage(msg.index) }
                ToolTip.visible: speakHover.hovered
                ToolTip.delay: 450
                ToolTip.text: speaking ? "Stop reading" : "Read aloud"
            }
        }
    }

    // Right-click anywhere on a message for its options. Only the right
    // button is taken, so selecting text, links and image clicks still work
    // (and a text selection survives the right-click for "Copy selection").
    MouseArea {
        objectName: "userMessageArea"
        visible: msg.mine
        x: userCol.x; y: userCol.y; width: userCol.width; height: userCol.height
        z: 10
        acceptedButtons: Qt.RightButton
        onPressed: (mouse) => msg.requestMenu(this, mouse.x, mouse.y)
    }
    MouseArea {
        objectName: "replyMessageArea"
        visible: !msg.mine
        x: replyRow.x; y: replyRow.y; width: replyRow.width; height: replyRow.height
        z: 10
        acceptedButtons: Qt.RightButton
        onPressed: (mouse) => msg.requestMenu(this, mouse.x, mouse.y)
    }

    // the readable centred column every row lines up on
    Item {
        id: column
        width: msg.columnWidth
        height: 1
        anchors.horizontalCenter: parent.horizontalCenter
    }
}
