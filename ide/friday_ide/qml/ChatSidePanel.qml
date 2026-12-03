import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Friday's docked workspace chat (state/logic in friday_ide/chat_ops.py).
Rectangle {
    id: chat
    objectName: "chatPanel"
    property int panelW: ide.state.panelW
    radius: 14
    color: ide.colors.sidebar
    border.color: ide.colors.border_soft
    clip: true
    readonly property var st: ide.state

    // left-edge drag to resize (invisible strip along the card's edge)
    Item {
        width: 6; height: parent.height; z: 5
        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.SizeHorCursor
            property real startX: 0
            property int startW: 0
            onPressed: (m) => { startX = mapToGlobal(m.x, 0).x; startW = chat.panelW }
            onPositionChanged: (m) => {
                if (!pressed) return
                const dx = startX - mapToGlobal(m.x, 0).x
                chat.panelW = Math.max(280, Math.min(640, startW + dx))
            }
            onReleased: ide.call("set_chat_width", [chat.panelW])
        }
    }

    // a second pass once Markdown replies / progress lines have laid out
    Timer { id: settleScroll; interval: 90; onTriggered: log.positionViewAtEnd() }

    Connections {
        target: ide
        function onEditorCommand(name, args) {
            if (name === "chatScrollEnd") { Qt.callLater(() => log.positionViewAtEnd()); settleScroll.restart() }
            else if (name === "chatDraft") { composer.text = args[0]; composer.forceActiveFocus(); composer.cursorPosition = composer.length }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 1
        spacing: 0

        // ---- header ----------------------------------------------------
        RowLayout {
            Layout.fillWidth: true
            Layout.preferredHeight: 58
            Layout.leftMargin: 14
            Layout.rightMargin: 8
            spacing: 10
            Rectangle {
                width: 32; height: 32; radius: 11
                color: ide.colors.editor; border.color: ide.colors.border
                Icon { anchors.centerIn: parent; width: 15; height: 15; name: "spark"; color: ide.colors.accent }
            }
            ColumnLayout {
                spacing: 1
                Layout.fillWidth: true
                Text { text: "Friday"; color: ide.colors.fg; font.pixelSize: 14; font.bold: true }
                Text { text: st.chatAgentLabel; color: ide.colors.fg_faint; font.pixelSize: 11 }
            }
            IconButton { icon: "download"; tip: "Export conversation"; radius: 8; onClicked: ide.call("chat_export", []) }
            IconButton { icon: "close"; tip: "Hide chat"; radius: 8; onClicked: ide.call("toggle_chat", []) }
        }
        Rectangle { Layout.fillWidth: true; Layout.leftMargin: 14; Layout.rightMargin: 14; Layout.preferredHeight: 1; color: ide.colors.border_soft }

        // ---- transcript + cards -----------------------------------------
        ListView {
            id: log
            objectName: "chatLog"
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.leftMargin: 14
            Layout.rightMargin: 8
            clip: true
            spacing: 14
            model: chatModel
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { }
            header: Item { width: 1; height: 10 }
            delegate: ColumnLayout {
                id: msg
                required property string role
                required property string text
                required property bool pending
                required property bool error
                required property string kind
                required property var lines
                required property bool head
                readonly property bool user: role === "you"
                readonly property bool progress: kind === "progress"
                objectName: progress ? "chatProgress" : "chatMessage"
                width: log.width - 10
                spacing: 4
                Text {
                    visible: msg.user || msg.head
                    Layout.alignment: msg.user ? Qt.AlignRight : Qt.AlignLeft
                    text: msg.user ? "You" : "✧  Friday"
                    color: msg.user ? ide.colors.fg_faint : ide.colors.fg_dim
                    font.pixelSize: 10
                    font.bold: !msg.user
                }
                Rectangle {
                    visible: !msg.progress || msg.text !== ""
                    Layout.alignment: msg.user ? Qt.AlignRight : Qt.AlignLeft
                    Layout.leftMargin: msg.user ? 24 : 18
                    Layout.preferredWidth: msg.user ? Math.min(body.implicitWidth + 26, msg.width - 24) : msg.width - 18
                    Layout.preferredHeight: body.implicitHeight + (msg.user ? 20 : 2)
                    radius: 13
                    color: msg.user ? ide.colors.list_sel : "transparent"
                    border.color: msg.user ? ide.colors.border : "transparent"
                    TextEdit {
                        id: body
                        x: msg.user ? 13 : 0
                        y: msg.user ? 10 : 1
                        width: parent.width - (msg.user ? 26 : 0)
                        readOnly: true
                        selectByMouse: true
                        wrapMode: Text.Wrap
                        textFormat: msg.user || msg.pending ? TextEdit.PlainText : TextEdit.MarkdownText
                        text: msg.error ? "⚠ " + msg.text : msg.text
                        color: msg.error ? ide.colors.term_err : msg.pending ? ide.colors.fg_faint : msg.user || msg.progress ? ide.colors.fg : ide.colors.fg_dim
                        font.pixelSize: 13
                        font.family: ide.state.uiFamily
                        selectionColor: ide.colors.border
                        onLinkActivated: (link) => ide.call("open_url", [link])
                        SequentialAnimation on opacity {
                            running: msg.pending; loops: Animation.Infinite
                            NumberAnimation { to: 0.45; duration: 700 }
                            NumberAnimation { to: 1; duration: 700 }
                        }
                    }
                }
                // what Friday actually did for this step (live: ◷ → ✓ / ✗)
                Item {
                    visible: msg.progress && msg.lines.length > 0
                    Layout.leftMargin: 18
                    Layout.preferredWidth: msg.width - 18
                    Layout.preferredHeight: actionCol.implicitHeight + 4
                    Rectangle { x: 0; y: 2; width: 2; height: parent.height - 4; radius: 1; color: ide.colors.accent; opacity: 0.55 }
                    ColumnLayout {
                        id: actionCol
                        objectName: "chatProgressLines"
                        x: 12; y: 2; width: parent.width - 12
                        spacing: 3
                        Repeater {
                            model: msg.lines
                            delegate: RowLayout {
                                required property var modelData
                                Layout.fillWidth: true
                                spacing: 7
                                Text {
                                    Layout.alignment: Qt.AlignTop
                                    Layout.preferredWidth: 14
                                    text: modelData.glyph
                                    font.pixelSize: 11; font.bold: true
                                    color: modelData.status === "done" ? ide.colors.success : modelData.status === "blocked" ? ide.colors.term_err : modelData.status === "in_progress" ? ide.colors.accent : ide.colors.fg_faint
                                    SequentialAnimation on opacity {
                                        running: modelData.status === "in_progress"; loops: Animation.Infinite
                                        NumberAnimation { to: 0.35; duration: 600 }
                                        NumberAnimation { to: 1; duration: 600 }
                                    }
                                }
                                Text {
                                    Layout.fillWidth: true
                                    wrapMode: Text.Wrap
                                    textFormat: Text.MarkdownText
                                    font.pixelSize: 11
                                    font.family: ide.state.uiFamily
                                    text: modelData.text + (modelData.detail ? "  —  " + modelData.detail : "")
                                    color: modelData.status === "blocked" ? ide.colors.term_err : modelData.status === "more" ? ide.colors.fg_faint : ide.colors.fg_dim
                                }
                            }
                        }
                    }
                }
                FlatButton {
                    visible: !msg.user && !msg.pending && !msg.progress
                    Layout.leftMargin: 14
                    text: "Copy"
                    implicitHeight: 22
                    flat: true
                    onClicked: ide.call("chat_copy", [msg.text])
                }
            }
            footer: ColumnLayout {
                width: log.width - 10
                spacing: 12
                Item { height: 2 }
                // build status card
                Rectangle {
                    visible: st.chatBuild.length > 0
                    Layout.fillWidth: true
                    Layout.preferredHeight: buildCol.implicitHeight + 18
                    radius: 13; color: ide.colors.input; border.color: ide.colors.border
                    ColumnLayout {
                        id: buildCol
                        x: 12; y: 9; width: parent.width - 24
                        spacing: 6
                        Text { text: "BUILD STATUS"; color: ide.colors.fg_dim; font.pixelSize: 10; font.bold: true }
                        Repeater {
                            model: st.chatBuild
                            delegate: Text {
                                required property var modelData
                                Layout.fillWidth: true
                                wrapMode: Text.Wrap
                                font.pixelSize: 11
                                text: ({in_progress: "◷", done: "✓", blocked: "!"}[modelData.status] || "○") + "  " + modelData.name + (modelData.detail ? " — " + modelData.detail : "")
                                color: modelData.status === "done" ? ide.colors.success : modelData.status === "blocked" ? ide.colors.term_err : modelData.status === "in_progress" ? ide.colors.fg : ide.colors.fg_faint
                            }
                        }
                    }
                }
                // decision options
                Rectangle {
                    visible: st.chatOptions.length > 0
                    Layout.fillWidth: true
                    Layout.preferredHeight: optCol.implicitHeight + 20
                    radius: 13; color: ide.colors.input; border.color: ide.colors.border
                    ColumnLayout {
                        id: optCol
                        x: 10; y: 10; width: parent.width - 20
                        spacing: 5
                        Text { text: "YOUR CHOICE"; color: ide.colors.fg_dim; font.pixelSize: 10; font.bold: true; Layout.leftMargin: 2 }
                        Repeater {
                            model: st.chatOptions
                            delegate: Rectangle {
                                required property string modelData
                                Layout.fillWidth: true
                                Layout.preferredHeight: Math.max(32, ot.implicitHeight + 14)
                                radius: 8
                                color: oh.hovered ? ide.colors.hover : ide.colors.list_sel
                                Text { id: ot; x: 10; width: parent.width - 20; anchors.verticalCenter: parent.verticalCenter; text: modelData; color: ide.colors.fg; font.pixelSize: 12; wrapMode: Text.Wrap }
                                HoverHandler { id: oh; cursorShape: Qt.PointingHandCursor }
                                TapHandler { onTapped: ide.call("chat_choose", [modelData]) }
                            }
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            Layout.topMargin: 4
                            TextField {
                                id: custom
                                Layout.fillWidth: true
                                implicitHeight: 30
                                placeholderText: "Or type your own answer…"
                                placeholderTextColor: ide.colors.fg_faint
                                color: ide.colors.fg
                                font.pixelSize: 11
                                background: Rectangle { radius: 8; color: ide.colors.input; border.color: ide.colors.border }
                                onAccepted: if (text.trim() !== "") { ide.call("chat_choose", [text.trim()]); text = "" }
                            }
                            IconButton { icon: "send"; tip: "Send custom answer"; onClicked: custom.accepted() }
                        }
                    }
                }
                Item { height: 6 }
            }
        }

        // ---- suggestions + Run program (Play icon next to Review changes) ----
        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 16
            Layout.rightMargin: 16
            Layout.bottomMargin: 8
            spacing: 6
            Repeater {
                model: [["Explain this file", "Explain the active file in this workspace."],
                        ["Review changes", "Review the current workspace changes."]]
                delegate: Rectangle {
                    required property var modelData
                    width: sl.implicitWidth + 22; height: 26; radius: 13
                    color: sh.hovered ? ide.colors.input : "transparent"
                    border.color: ide.colors.border
                    Text { id: sl; anchors.centerIn: parent; text: modelData[0]; color: ide.colors.fg_dim; font.pixelSize: 10 }
                    HoverHandler { id: sh; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: ide.call("chat_use_prompt", [modelData[1]]) }
                }
            }
            Rectangle {
                id: runProgramBtn
                objectName: "chatRunProgramButton"
                width: 28; height: 26; radius: 13
                color: runProgHover.hovered ? Qt.rgba(0.13, 0.77, 0.37, 0.18) : "transparent"
                border.color: runProgHover.hovered ? "#22C55E" : ide.colors.border
                Behavior on color { ColorAnimation { duration: 140 } }
                Icon {
                    anchors.centerIn: parent
                    width: 12; height: 12
                    name: "play-solid"
                    color: runProgHover.hovered ? "#22C55E" : ide.colors.success
                }
                HoverHandler { id: runProgHover; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: ide.call("chat_run_program", []) }
                ToolTip.visible: runProgHover.hovered
                ToolTip.delay: 350
                ToolTip.text: "Run program (open live preview)"
            }
            Item { Layout.fillWidth: true }
        }

        // ---- composer --------------------------------------------------
        Rectangle {
            Layout.fillWidth: true
            Layout.leftMargin: 14
            Layout.rightMargin: 14
            Layout.preferredHeight: Math.min(200, composer.implicitHeight + 24) + 42
            radius: 15
            color: ide.colors.input
            objectName: "chatComposerFrame"
            readonly property color glow: composer.activeFocus ? "#3B82F6" : ide.colors.border
            border.color: glow
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 10
                spacing: 4
                ScrollView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    TextArea {
                        id: composer
                        objectName: "chatComposer"
                        placeholderText: "Ask Friday about your workspace…"
                        placeholderTextColor: ide.colors.fg_faint
                        color: ide.colors.fg
                        font.pixelSize: 13
                        wrapMode: TextEdit.Wrap
                        selectByMouse: true
                        background: Item { }
                        padding: 2
                        // 2px accent-blue caret that blinks while focused
                        cursorDelegate: Rectangle {
                            objectName: "chatCaret"
                            width: 2
                            color: "#3B82F6"
                            visible: composer.activeFocus
                            SequentialAnimation on opacity {
                                running: composer.activeFocus
                                loops: Animation.Infinite
                                NumberAnimation { to: 0; duration: 530; easing.type: Easing.InOutQuad }
                                NumberAnimation { to: 1; duration: 530; easing.type: Easing.InOutQuad }
                            }
                        }
                        onTextChanged: ide.call("chat_set_draft", [text])
                        Keys.onPressed: (e) => {
                            if (e.key === Qt.Key_Escape && st.chatPending) {
                                ide.call("chat_stop", [])
                                e.accepted = true
                                return
                            }
                            if ((e.key === Qt.Key_Return || e.key === Qt.Key_Enter) && !(e.modifiers & Qt.ShiftModifier)) {
                                if (!st.chatPending && (text.trim() !== "" || st.chatRefs.length > 0)) {
                                    if (ide.call("chat_submit", [text])) text = ""
                                }
                                e.accepted = true
                            }
                        }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    IconButton { icon: "clip"; tip: "Add workspace file references · not an upload"; onClicked: ide.call("chat_attach", []) }
                    Text {
                        Layout.fillWidth: true
                        text: st.chatRefs.length ? st.chatRefs[0].split("/").pop() + (st.chatRefs.length > 1 ? " +" + (st.chatRefs.length - 1) : "") + "  ×" : "Add context"
                        color: ide.colors.fg_faint
                        font.pixelSize: 10
                        elide: Text.ElideRight
                        TapHandler { onTapped: st.chatRefs.length ? ide.call("chat_clear_refs", []) : ide.call("chat_attach", []) }
                    }
                    IconButton {
                        objectName: "chatMic"
                        icon: "mic"
                        tip: "Voice input · click to record, click again to transcribe"
                        active: st.chatMic
                        iconColor: st.chatMic ? "#3B82F6" : (hovered ? ide.colors.fg : ide.colors.fg_dim)
                        onClicked: ide.call("chat_toggle_mic", [])
                    }
                    Rectangle {
                        id: sendBtn
                        objectName: "chatSend"
                        // Matches the Chat panel (friday_chat/qml/Composer.qml):
                        // while Friday is working, the send button morphs into Stop.
                        readonly property bool stopMode: st.chatPending
                        readonly property bool canSend: !st.chatPending && (composer.text.trim() !== "" || st.chatRefs.length > 0)
                        readonly property bool live: canSend || stopMode
                        width: 36; height: 36; radius: 11
                        color: !live ? ide.colors.editor : sendHover.hovered ? Qt.lighter(ide.colors.accent, 1.12) : ide.colors.accent
                        border.color: live ? "transparent" : ide.colors.border_soft
                        scale: sendTap.pressed && live ? 0.9 : 1
                        Behavior on color { ColorAnimation { duration: 180 } }
                        Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
                        Icon {
                            anchors.centerIn: parent
                            width: 18; height: 18
                            name: "arrow-up"
                            color: sendBtn.live ? ide.colors.editor : ide.colors.fg_faint
                            opacity: sendBtn.stopMode ? 0 : 1
                            rotation: sendBtn.stopMode ? 90 : 0
                            Behavior on color { ColorAnimation { duration: 180 } }
                            Behavior on opacity { NumberAnimation { duration: 160 } }
                            Behavior on rotation { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                        }
                        Icon {
                            objectName: "chatStopIcon"
                            anchors.centerIn: parent
                            width: 20; height: 20
                            name: "stop-solid"
                            color: ide.colors.editor
                            opacity: sendBtn.stopMode ? 1 : 0
                            scale: sendBtn.stopMode ? 1 : 0.5
                            Behavior on opacity { NumberAnimation { duration: 160 } }
                            Behavior on scale { NumberAnimation { duration: 220; easing.type: Easing.OutBack } }
                        }
                        HoverHandler { id: sendHover; cursorShape: sendBtn.live ? Qt.PointingHandCursor : Qt.ArrowCursor }
                        TapHandler {
                            id: sendTap
                            onTapped: {
                                if (sendBtn.stopMode) ide.call("chat_stop", [])
                                else if (sendBtn.canSend) {
                                    if (ide.call("chat_submit", [composer.text])) composer.text = ""
                                }
                            }
                        }
                        ToolTip.visible: sendHover.hovered
                        ToolTip.delay: 550
                        ToolTip.text: sendBtn.stopMode ? "Stop response \u00b7 Esc" : "Send message \u00b7 Enter"
                    }
                }
            }

            // ---- Post-task feedback overlay ("Did you like it?" + 👍 / 👎) ----
            Rectangle {
                id: feedbackOverlay
                objectName: "chatFeedbackOverlay"
                visible: !!st.chatFeedbackOpen && !st.chatPending
                anchors.fill: parent
                radius: 15
                z: 15
                color: ide.colors.panel
                border.color: ide.colors.border
                MouseArea { anchors.fill: parent }
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 14
                    anchors.rightMargin: 10
                    spacing: 8
                    Text {
                        Layout.fillWidth: true
                        text: "Did you like it?"
                        color: ide.colors.fg_bright
                        font.pixelSize: 13
                        font.bold: true
                        elide: Text.ElideRight
                    }
                    Rectangle {
                        id: thumbUpBtn
                        objectName: "chatThumbUp"
                        width: 36; height: 34; radius: 10
                        color: upHover.hovered ? Qt.rgba(0.13, 0.77, 0.37, 0.26) : Qt.rgba(0.13, 0.77, 0.37, 0.14)
                        border.color: "#22C55E"
                        Icon {
                            anchors.centerIn: parent
                            width: 16; height: 16
                            name: "thumb-up"
                            color: "#22C55E"
                        }
                        HoverHandler { id: upHover; cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: ide.call("chat_rate_task", [true]) }
                        ToolTip.visible: upHover.hovered
                        ToolTip.delay: 300
                        ToolTip.text: "Thumbs up — save as preferred style"
                    }
                    Rectangle {
                        id: thumbDownBtn
                        objectName: "chatThumbDown"
                        width: 36; height: 34; radius: 10
                        color: downHover.hovered ? Qt.rgba(0.94, 0.27, 0.27, 0.26) : Qt.rgba(0.94, 0.27, 0.27, 0.14)
                        border.color: "#EF4444"
                        Icon {
                            anchors.centerIn: parent
                            width: 16; height: 16
                            name: "thumb-down"
                            color: "#EF4444"
                        }
                        HoverHandler { id: downHover; cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: ide.call("chat_rate_task", [false]) }
                        ToolTip.visible: downHover.hovered
                        ToolTip.delay: 300
                        ToolTip.text: "Thumbs down — don't use this style again"
                    }
                    IconButton {
                        objectName: "chatFeedbackDismiss"
                        icon: "close"
                        width: 24; height: 24; iconSize: 11; radius: 7
                        tip: "Dismiss"
                        onClicked: ide.call("chat_dismiss_feedback", [])
                    }
                }
            }
        }
        Text {
            visible: (st.chatNotice || "").length > 0
            Layout.fillWidth: true
            Layout.topMargin: 5
            Layout.bottomMargin: 8
            horizontalAlignment: Text.AlignHCenter
            text: st.chatNotice
            color: ide.colors.fg_faint
            font.pixelSize: 9
            elide: Text.ElideRight
        }
        Item { visible: (st.chatNotice || "").length === 0; height: 8 }
    }

    // ---- In-Chat Pop Modal (Clarification Wizard, Pause & Framework Install) ----
    Rectangle {
        id: modalScrim
        objectName: "chatPopModal"
        visible: !!st.chatModalOpen
        anchors.fill: parent
        radius: 14
        z: 45
        color: Qt.rgba(0, 0, 0, 0.62)

        property int qIndex: 0
        property var answers: ({})
        property string selectedOption: ""
        readonly property var modalData: st.chatModal || ({})
        readonly property var questions: modalData.questions || []
        readonly property int qCount: questions.length
        readonly property var currentQ: qCount > 0 && qIndex < qCount ? questions[qIndex] : ({})

        function syncCurrentStep() {
            const qid = currentQ.id || ("q" + qIndex)
            const saved = answers[qid] || ""
            const opts = currentQ.options || []
            if (opts.indexOf(saved) >= 0) {
                selectedOption = saved
                modalCustomInput.text = ""
            } else {
                selectedOption = ""
                modalCustomInput.text = saved
            }
        }

        function saveCurrentStep() {
            if (qCount === 0) return
            const qid = currentQ.id || ("q" + qIndex)
            const custom = modalCustomInput.text.trim()
            let val = ""
            if (selectedOption !== "" && custom !== "")
                val = selectedOption + " — " + custom
            else if (custom !== "")
                val = custom
            else if (selectedOption !== "")
                val = selectedOption
            else if ((currentQ.options || []).length > 0)
                val = currentQ.options[0]
            const next = Object.assign({}, answers)
            if (val !== "") next[qid] = val
            answers = next
        }

        function submitAll() {
            saveCurrentStep()
            const finalMap = Object.assign({}, answers)
            for (let i = 0; i < questions.length; ++i) {
                const q = questions[i]
                const qid = q.id || ("q" + i)
                if (!finalMap[qid] && (q.options || []).length > 0)
                    finalMap[qid] = q.options[0]
            }
            ide.call("chat_submit_modal", [JSON.stringify(finalMap)])
        }

        onModalDataChanged: {
            qIndex = 0
            answers = ({})
            selectedOption = ""
            modalCustomInput.text = ""
            Qt.callLater(syncCurrentStep)
        }

        MouseArea { anchors.fill: parent }

        Rectangle {
            id: modalCard
            objectName: "chatPopModalCard"
            anchors.centerIn: parent
            width: Math.min(parent.width - 24, 460)
            height: Math.min(parent.height - 28, modalCol.implicitHeight + 32)
            radius: 14
            color: ide.colors.panel
            border.color: ide.colors.border
            clip: true

            ColumnLayout {
                id: modalCol
                x: 16; y: 16
                width: parent.width - 32
                spacing: 10

                // Header badge + step counter + close
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Rectangle {
                        height: 20
                        width: badgeLbl.implicitWidth + 14
                        radius: 6
                        color: modalScrim.modalData.modal_type === "framework_install"
                               ? Qt.rgba(0.96, 0.62, 0.04, 0.18)
                               : Qt.rgba(0.23, 0.51, 0.96, 0.18)
                        border.color: modalScrim.modalData.modal_type === "framework_install"
                                      ? "#F59E0B" : "#3B82F6"
                        Text {
                            id: badgeLbl
                            anchors.centerIn: parent
                            font.pixelSize: 9
                            font.bold: true
                            color: modalScrim.modalData.modal_type === "framework_install"
                                   ? "#F59E0B" : "#60A5FA"
                            text: modalScrim.modalData.modal_type === "framework_install"
                                  ? "FRAMEWORK INSTALL"
                                  : modalScrim.modalData.modal_type === "clarification"
                                    ? ("BUILD CLARIFICATION · " + (modalScrim.qIndex + 1) + " / " + Math.max(1, modalScrim.qCount))
                                    : "FRIDAY NEEDS YOUR CHOICE"
                        }
                    }
                    Item { Layout.fillWidth: true }
                    IconButton {
                        icon: "close"
                        width: 24; height: 24; iconSize: 11; radius: 7
                        tip: "Close modal"
                        onClicked: ide.call("chat_cancel_modal", [])
                    }
                }

                Text {
                    Layout.fillWidth: true
                    text: modalScrim.modalData.title || "Friday Question"
                    color: ide.colors.fg_bright
                    font.pixelSize: 14
                    font.bold: true
                    wrapMode: Text.WordWrap
                }

                Text {
                    Layout.fillWidth: true
                    visible: text !== ""
                    text: modalScrim.currentQ.why || modalScrim.modalData.subtitle || ""
                    color: ide.colors.fg_dim
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }

                Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: ide.colors.border_soft }

                Text {
                    Layout.fillWidth: true
                    text: modalScrim.currentQ.question || ""
                    color: ide.colors.fg
                    font.pixelSize: 12
                    font.bold: true
                    wrapMode: Text.WordWrap
                }

                // Scrollable options + custom input
                Flickable {
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.min(250, optInner.implicitHeight)
                    contentHeight: optInner.implicitHeight
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar { }

                    ColumnLayout {
                        id: optInner
                        width: parent.width
                        spacing: 6

                        Repeater {
                            model: modalScrim.currentQ.options || []
                            delegate: Rectangle {
                                required property string modelData
                                required property int index
                                readonly property bool picked: modalScrim.selectedOption === modelData
                                Layout.fillWidth: true
                                Layout.preferredHeight: Math.max(34, optTxt.implicitHeight + 14)
                                radius: 9
                                color: picked ? ide.colors.list_sel : (optHov.hovered ? ide.colors.hover : ide.colors.input)
                                border.color: picked ? ide.colors.accent : ide.colors.border_soft
                                RowLayout {
                                    anchors.fill: parent
                                    anchors.leftMargin: 10
                                    anchors.rightMargin: 10
                                    spacing: 8
                                    Rectangle {
                                        width: 14; height: 14; radius: 7
                                        color: picked ? ide.colors.accent : "transparent"
                                        border.color: picked ? ide.colors.accent : ide.colors.fg_faint
                                    }
                                    Text {
                                        id: optTxt
                                        Layout.fillWidth: true
                                        text: modelData
                                        color: ide.colors.fg
                                        font.pixelSize: 11
                                        wrapMode: Text.WordWrap
                                    }
                                }
                                HoverHandler { id: optHov; cursorShape: Qt.PointingHandCursor }
                                TapHandler {
                                    onTapped: {
                                        modalScrim.selectedOption = (modalScrim.selectedOption === modelData ? "" : modelData)
                                    }
                                }
                            }
                        }

                        TextArea {
                            id: modalCustomInput
                            objectName: "chatModalCustomInput"
                            Layout.fillWidth: true
                            Layout.preferredHeight: 54
                            placeholderText: modalScrim.currentQ.placeholder || "Or write your own answer…"
                            placeholderTextColor: ide.colors.fg_faint
                            color: ide.colors.fg
                            font.pixelSize: 11
                            wrapMode: TextEdit.Wrap
                            selectByMouse: true
                            padding: 8
                            background: Rectangle {
                                radius: 9
                                color: ide.colors.input
                                border.color: modalCustomInput.activeFocus ? ide.colors.accent : ide.colors.border
                            }
                        }
                    }
                }

                // Footer navigation buttons
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    FlatButton {
                        visible: modalScrim.qCount > 1 && modalScrim.qIndex > 0
                        text: "Back"
                        implicitHeight: 30
                        onClicked: {
                            modalScrim.saveCurrentStep()
                            modalScrim.qIndex = Math.max(0, modalScrim.qIndex - 1)
                            modalScrim.syncCurrentStep()
                        }
                    }
                    Item { Layout.fillWidth: true }
                    Rectangle {
                        objectName: "chatModalPrimaryBtn"
                        height: 32
                        width: primLbl.implicitWidth + 28
                        radius: 9
                        color: primHov.hovered ? Qt.lighter(ide.colors.accent, 1.1) : ide.colors.accent
                        Text {
                            id: primLbl
                            anchors.centerIn: parent
                            color: ide.colors.editor
                            font.pixelSize: 11
                            font.bold: true
                            text: (modalScrim.qIndex + 1 < modalScrim.qCount)
                                  ? "Next →"
                                  : (modalScrim.modalData.submit_label || "Continue")
                        }
                        HoverHandler { id: primHov; cursorShape: Qt.PointingHandCursor }
                        TapHandler {
                            onTapped: {
                                if (modalScrim.qIndex + 1 < modalScrim.qCount) {
                                    modalScrim.saveCurrentStep()
                                    modalScrim.qIndex = modalScrim.qIndex + 1
                                    modalScrim.syncCurrentStep()
                                } else {
                                    modalScrim.submitAll()
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
