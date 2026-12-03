import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Dialogs
import QtCore
import "../../settings_panel/qml" as Shared

// Friday's Chat panel in Qt Quick. Inside Friday, `host` is the panel
// manager's adapter (friday_chat.ChatPanel); standalone it is null.
ApplicationWindow {
    id: win
    objectName: "chatWindow"
    width: 1100
    height: 740
    minimumWidth: 560
    minimumHeight: 460
    visible: false
    title: "Chat"
    color: "transparent"
    // Qt.Tool = no taskbar button (like Friday's circle and the other panels).
    flags: Qt.Tool | Qt.FramelessWindowHint
    font.family: "Segoe UI"

    property bool isClosing: false
    readonly property bool managed: typeof host !== "undefined" && host !== null
    readonly property bool canMinimize: managed
    // Below 850 px the history becomes a slide-over drawer.
    readonly property bool compact: frame.width < 850
    property bool sidebarOpen: false
    onCompactChanged: sidebarOpen = false

    // Friday's active-panel glow (same rules as the other panels).
    property bool activePanel: false
    property string fridayState: "idle"
    property bool fridayError: false
    readonly property bool glowPulse: activePanel && fridayState === "idle"
    readonly property color statusColor:
        fridayState === "responding" && fridayError ? "#e74c3c"
        : (fridayState === "listening" || fridayState === "loading") ? "#3b82f6"
        : fridayState === "responding" ? "#2ecc71" : theme.accent

    signal finished()
    onClosing: (close) => {
        if (managed && !isClosing) {     // e.g. Alt+F4: let the manager close it
            close.accepted = false
            host.requestClose()
            return
        }
        finished()
    }

    function requestMinimize() { if (managed) host.requestMinimize(); else animatedHide() }
    function requestClose() { if (managed) host.requestClose(); else animatedClose() }

    palette.window: chat.background
    palette.windowText: chat.text
    palette.base: chat.input
    palette.text: chat.text
    palette.button: chat.surface
    palette.buttonText: chat.text
    palette.highlight: chat.border
    palette.highlightedText: chat.text
    palette.placeholderText: chat.muted
    palette.toolTipBase: chat.surface
    palette.toolTipText: chat.body
    palette.mid: chat.border
    palette.dark: chat.border
    palette.light: chat.hover

    function animatedClose() {
        if (isClosing) return
        isClosing = true
        hideAnim.stop()
        closeAnim.start()
    }
    function animatedHide() {
        if (isClosing || !visible) return
        hideAnim.start()
    }
    function reveal() {
        if (isClosing) return
        hideAnim.stop()
        if (!visible) {
            frame.opacity = 0
            frame.scale = 0.97
            visible = true
            openAnim.start()
        }
        raise()
        requestActivate()
    }

    // -- chat actions ----------------------------------------------------------
    function sendNow() {
        if (!composer.canSend) return
        backend.send(composer.text)      // clears the composer when accepted
        composer.focusInput()
    }
    function newConversation() {
        backend.newConversation(composer.text)
        sidebarOpen = false
    }
    function switchTo(id) {
        backend.switchConversation(id, composer.text)
        sidebarOpen = false
    }
    function confirmDelete(id) {
        dialog.ask("Delete this conversation?",
                   "This removes the conversation saved on this device. It can\u2019t be undone.",
                   "Delete", () => backend.deleteConversation(id))
    }
    function exportConversation() {
        exportDialog.selectedFile = StandardPaths.writableLocation(StandardPaths.DocumentsLocation)
                                    + "/" + backend.exportFileName()
        exportDialog.open()
    }
    function openMessageMenu(info) {
        messageMenu.info = info
        messageMenu.close()
        const w = messageMenu.width, h = messageMenu.implicitHeight
        messageMenu.x = Math.max(8, Math.min(info.sceneX, win.width - w - 8))
        messageMenu.y = info.sceneY + h + 8 > win.height ? Math.max(8, info.sceneY - h) : info.sceneY
        messageMenu.open()
    }
    function openSettings(page) {
        if (managed) host.openSettings(page)
        else backend.openSettings(page)
    }
    // Follow the newest message while you're at the end; scrolling up
    // (wheel, drag, touchpad) lets go until you come back down.
    property bool followEnd: true
    function scrollToEnd(animated) {
        followEnd = true
        const target = transcript.originY + Math.max(0, transcript.contentHeight - transcript.height)
        if (animated && Math.abs(target - transcript.contentY) > 2) wheel.glideTo(target, 380)
        else transcript.positionViewAtEnd()
    }

    Component.onCompleted: {
        if (typeof startGeometry !== "undefined" && startGeometry.length === 4) {
            x = startGeometry[0]; y = startGeometry[1]
            width = startGeometry[2]; height = startGeometry[3]
        }
        visible = true
        openAnim.start()
        requestActivate()
        if (typeof initialPrompt === "string" && initialPrompt.length) backend.usePrompt(initialPrompt)
        Qt.callLater(() => { scrollToEnd(false); composer.focusInput(); backend.announceLoadProblems() })
    }

    Connections {
        target: backend
        function onNotice(text) { toast.show(text) }
        function onComposerReplaced(text) { composer.replaceText(text) }
        function onConversationShown() {
            swapAnim.restart()
            Qt.callLater(() => scrollToEnd(false))
        }
        function onMessageAdded(who) {
            // Always follow your own message; follow replies when you're at the end.
            if (who === "user" || win.nearEnd) Qt.callLater(() => scrollToEnd(true))
        }
        function onPendingChanged() { if (backend.pending && win.nearEnd) Qt.callLater(() => scrollToEnd(true)) }
    }
    readonly property bool nearEnd: transcript.contentHeight <= transcript.height
        || transcript.contentY >= transcript.originY + transcript.contentHeight - transcript.height - 140

    Shortcut { sequences: ["Ctrl+N"]; onActivated: win.newConversation() }
    Shortcut {
        sequences: ["Escape"]
        onActivated: {
            if (messageMenu.opened) messageMenu.close()
            else if (moreMenu.opened) moreMenu.close()
            else if (backend.pending) backend.stopReply()
            else if (backend.speakingIndex >= 0) backend.stopSpeaking()
            else if (win.sidebarOpen) win.sidebarOpen = false
        }
    }

    // -- window chrome -----------------------------------------------------------
    Rectangle {
        id: frame
        anchors.fill: parent
        radius: 12
        color: chat.outside
        border.color: chat.border
        border.width: 1
        clip: true
        opacity: 0
        scale: 0.97

        ParallelAnimation {
            id: openAnim
            OpacityAnimator { target: frame; from: 0; to: 1; duration: 200; easing.type: Easing.OutCubic }
            ScaleAnimator { target: frame; from: 0.97; to: 1; duration: 260; easing.type: Easing.OutCubic }
        }
        SequentialAnimation {
            id: closeAnim
            ParallelAnimation {
                OpacityAnimator { target: frame; to: 0; duration: 150; easing.type: Easing.InCubic }
                ScaleAnimator { target: frame; to: 0.97; duration: 150; easing.type: Easing.InCubic }
            }
            ScriptAction { script: win.close() }
        }
        SequentialAnimation {
            id: hideAnim
            ParallelAnimation {
                OpacityAnimator { target: frame; to: 0; duration: 150; easing.type: Easing.InCubic }
                ScaleAnimator { target: frame; to: 0.97; duration: 150; easing.type: Easing.InCubic }
            }
            ScriptAction { script: win.hide() }
        }

        // Titlebar
        Item {
            id: titlebar
            anchors { left: parent.left; right: parent.right; top: parent.top }
            height: 36
            DragHandler { target: null; onActiveChanged: if (active) win.startSystemMove() }
            TapHandler { onDoubleTapped: win.visibility === Window.Maximized ? win.showNormal() : win.showMaximized() }
            Row {
                anchors { left: parent.left; leftMargin: 16; verticalCenter: parent.verticalCenter }
                spacing: 8
                Icon { name: "chat"; size: 14; color: chat.muted; anchors.verticalCenter: parent.verticalCenter }
                Text { text: "Chat"; color: chat.secondary; font.pixelSize: 12; font.bold: true; anchors.verticalCenter: parent.verticalCenter }
            }
            Row {
                anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter }
                spacing: 2
                ChromeButton { objectName: "minimizeButton"; glyph: "\u2013"; visible: win.canMinimize; onClicked: win.requestMinimize() }
                ChromeButton { objectName: "closeButton"; glyph: "\u2715"; danger: true; onClicked: win.requestClose() }
            }
        }

        // The shell: sidebar + conversation
        Rectangle {
            id: shell
            anchors { top: titlebar.bottom; left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: 10; rightMargin: 10; bottomMargin: 10 }
            radius: 18
            color: chat.background
            border.color: chat.border_soft
            clip: true

            // -- conversation area ------------------------------------------------
            Item {
                id: mainArea
                anchors { top: parent.top; bottom: parent.bottom; right: parent.right; left: parent.left }
                anchors.leftMargin: win.compact ? 0 : sidebar.width + 10
                Behavior on anchors.leftMargin { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
                readonly property real readable: Math.min(width - 48, 820)

                // header
                RowLayout {
                    id: header
                    anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: 20; rightMargin: 18 }
                    height: 76
                    spacing: 8
                    IconButton {
                        objectName: "sidebarToggle"
                        visible: win.compact
                        iconName: "sidebar"
                        tip: "Show conversation history"
                        active: win.sidebarOpen
                        onClicked: win.sidebarOpen = !win.sidebarOpen
                    }
                    Text {
                        id: titleLabel
                        objectName: "titleLabel"
                        Layout.fillWidth: true
                        Layout.leftMargin: win.compact ? 4 : 4
                        text: backend.title
                        color: chat.text
                        font.pixelSize: 17
                        font.bold: true
                        elide: Text.ElideRight
                    }
                    // presence badge: Settings -> Profile (hidden until you add one)
                    Rectangle {
                        id: presence
                        objectName: "presenceBadge"
                        readonly property bool hasProfile: backend.presenceName.length > 0 || backend.presencePhoto.length > 0
                        visible: hasProfile && mainArea.width > 640
                        implicitWidth: presenceRow.implicitWidth + 16
                        implicitHeight: 32
                        radius: 16
                        color: "transparent"
                        border.color: chat.border_soft
                        RowLayout {
                            id: presenceRow
                            anchors { left: parent.left; leftMargin: 4; verticalCenter: parent.verticalCenter }
                            spacing: 7
                            Avatar { size: 24; source: backend.presencePhoto; initials: backend.presenceInitials }
                            Text {
                                objectName: "presenceName"
                                text: backend.presenceName
                                color: chat.text
                                font.pixelSize: 12
                                font.bold: true
                                Layout.maximumWidth: 140
                                elide: Text.ElideRight
                            }
                        }
                    }
                    ModelPicker {
                        id: picker
                        visible: mainArea.width > 520
                        onManageRequested: win.openSettings("keys")
                    }
                    IconButton { objectName: "exportButton"; iconName: "download"; tip: "Export conversation"; onClicked: win.exportConversation() }
                    IconButton {
                        id: moreBtn
                        objectName: "moreButton"
                        iconName: "more"
                        tip: "Conversation options"
                        active: moreMenu.opened
                        onClicked: moreMenu.opened ? moreMenu.close() : moreMenu.open()

                        Popup {
                            id: moreMenu
                            objectName: "moreMenu"
                            y: moreBtn.height + 8
                            x: moreBtn.width - width
                            width: 220
                            padding: 6
                            transformOrigin: Popup.TopRight
                            enter: Transition {
                                ParallelAnimation {
                                    NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 150 }
                                    NumberAnimation { property: "scale"; from: 0.94; to: 1; duration: 220; easing.type: Easing.OutCubic }
                                }
                            }
                            exit: Transition {
                                ParallelAnimation {
                                    NumberAnimation { property: "opacity"; to: 0; duration: 120 }
                                    NumberAnimation { property: "scale"; to: 0.97; duration: 120 }
                                }
                            }
                            background: Rectangle { radius: 12; color: chat.surface; border.color: chat.border }
                            contentItem: Column {
                                spacing: 2
                                MenuRow {
                                    visible: backend.canHandoff
                                    iconName: "code"
                                    label: backend.handoffPending ? "Moving to the IDE\u2026" : "Continue in IDE"
                                    enabled: !backend.handoffPending
                                    onTriggered: { moreMenu.close(); backend.handoffToIde(composer.text) }
                                }
                                MenuRow { iconName: "download"; label: "Export conversation"; onTriggered: { moreMenu.close(); win.exportConversation() } }
                                MenuRow { iconName: "sliders"; label: "Reply models\u2026"; visible: backend.isSettingsBacked; onTriggered: { moreMenu.close(); win.openSettings("keys") } }
                                Rectangle { width: parent.width; height: 1; color: chat.border_soft }
                                MenuRow { iconName: "trash"; label: "Delete conversation"; danger: true; onTriggered: { moreMenu.close(); win.confirmDelete(backend.activeId) } }
                            }
                        }
                    }
                }
                Rectangle { id: headerRule; anchors { left: parent.left; right: parent.right; top: header.bottom; leftMargin: 20; rightMargin: 20 } height: 1; color: chat.border_soft }

                // transcript
                Item {
                    id: transcriptArea
                    anchors { left: parent.left; right: parent.right; top: headerRule.bottom; bottom: composerArea.top }

                    ListView {
                        id: transcript
                        objectName: "transcript"
                        anchors.fill: parent
                        clip: true
                        model: backend.messages
                        boundsBehavior: Flickable.StopAtBounds
                        cacheBuffer: 1200
                        opacity: backend.empty ? 0 : 1
                        Behavior on opacity { NumberAnimation { duration: 200 } }
                        ScrollBar.vertical: ScrollBar {
                            id: vbar
                            policy: ScrollBar.AsNeeded
                            contentItem: Rectangle {
                                implicitWidth: 5
                                radius: 3
                                color: chat.border
                                opacity: vbar.active ? 0.9 : 0
                                Behavior on opacity { NumberAnimation { duration: 300 } }
                            }
                            background: null
                        }

                        header: Item {
                            width: transcript.width
                            height: 62
                            Rectangle {
                                anchors.centerIn: parent
                                width: dayText.implicitWidth + 22
                                height: 23
                                radius: 9
                                color: chat.surface
                                Text { id: dayText; anchors.centerIn: parent; text: backend.dayLabel; color: chat.muted; font.pixelSize: 10 }
                            }
                        }
                        delegate: MessageDelegate {
                            columnWidth: mainArea.readable
                            onContextRequested: (info) => win.openMessageMenu(info)
                        }
                        footer: Item {
                            id: typing
                            objectName: "typingIndicator"
                            width: transcript.width
                            height: backend.pending ? (backend.waitingKind === "image" ? 56 + 228 : 56) : 8
                            Behavior on height { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
                            Loader {
                                active: backend.pending
                                x: (typing.width - mainArea.readable) / 2
                                y: 4
                                sourceComponent: typingRow
                            }
                        }
                        add: Transition {
                            ParallelAnimation {
                                NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 280; easing.type: Easing.OutCubic }
                                NumberAnimation { property: "scale"; from: 0.97; to: 1; duration: 320; easing.type: Easing.OutCubic }
                            }
                        }
                        Component {
                            id: typingRow
                            Column {
                                spacing: 12
                                opacity: 0
                                Component.onCompleted: opacity = 1
                                Behavior on opacity { NumberAnimation { duration: 240 } }
                                Row {
                                    spacing: 12
                                    Rectangle {
                                        width: 30; height: 30; radius: 10
                                        color: chat.surface
                                        border.color: chat.border_soft
                                        Icon { anchors.centerIn: parent; name: backend.waitingKind === "image" ? "image" : "spark"; size: 16; color: chat.accent }
                                    }
                                    TypingDots {
                                        visible: backend.streamingText.length === 0
                                        anchors.verticalCenter: parent.verticalCenter
                                    }
                                    Text {
                                        objectName: "waitingText"
                                        visible: backend.streamingText.length === 0 || backend.waitingKind === "image"
                                        anchors.verticalCenter: parent.verticalCenter
                                        text: backend.waitingText
                                        color: chat.muted
                                        font.pixelSize: 13
                                    }
                                }
                                Text {
                                    objectName: "streamingPreview"
                                    visible: backend.streamingText.length > 0
                                    x: 42
                                    width: Math.max(120, mainArea.readable - 42)
                                    text: backend.streamingText
                                    color: chat.body
                                    font.pixelSize: 15
                                    lineHeight: 1.5
                                    wrapMode: Text.Wrap
                                }
                                // the picture-to-be: a shimmering canvas while the
                                // Image Generation engine renders
                                Rectangle {
                                    id: canvas
                                    objectName: "imagePlaceholder"
                                    visible: backend.waitingKind === "image"
                                    x: 42
                                    width: Math.min(320, mainArea.readable - 42)
                                    height: 210
                                    radius: 16
                                    color: chat.surface
                                    border.color: chat.border
                                    opacity: visible ? 1 : 0
                                    Behavior on opacity { NumberAnimation { duration: 260 } }
                                    Item {
                                        anchors { fill: parent; margins: 6 }
                                        clip: true
                                        Rectangle { anchors.fill: parent; radius: 11; color: chat.hover }
                                        Rectangle {
                                            id: canvasSheen
                                            width: parent.width * 0.5
                                            height: parent.height
                                            opacity: 0.6
                                            gradient: Gradient {
                                                orientation: Gradient.Horizontal
                                                GradientStop { position: 0.0; color: "transparent" }
                                                GradientStop { position: 0.5; color: chat.border }
                                                GradientStop { position: 1.0; color: "transparent" }
                                            }
                                            XAnimator on x {
                                                from: -canvasSheen.width; to: canvasSheen.parent.width
                                                duration: 1400; loops: Animation.Infinite
                                                running: canvas.visible
                                            }
                                        }
                                        Icon {
                                            id: canvasIcon
                                            anchors.centerIn: parent
                                            name: "image"; size: 30; color: chat.muted
                                            SequentialAnimation on opacity {
                                                running: canvas.visible
                                                loops: Animation.Infinite
                                                NumberAnimation { from: 0.35; to: 0.9; duration: 900; easing.type: Easing.InOutSine }
                                                NumberAnimation { from: 0.9; to: 0.35; duration: 900; easing.type: Easing.InOutSine }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                        Shared.SmoothWheel { id: wheel; flick: transcript }
                        onContentYChanged: if (!wheel.anim.running) win.followEnd = win.nearEnd
                        onContentHeightChanged: if (win.followEnd && !wheel.anim.running) transcript.positionViewAtEnd()
                        onHeightChanged: if (win.followEnd && !wheel.anim.running) Qt.callLater(transcript.positionViewAtEnd)
                        Connections {
                            target: wheel.anim
                            function onFinished() { if (win.followEnd) transcript.positionViewAtEnd() }
                        }
                    }

                    // swap: a short fade + rise when another conversation opens
                    SequentialAnimation {
                        id: swapAnim
                        PropertyAction { target: swapShift; property: "y"; value: 10 }
                        PropertyAction { target: transcriptArea; property: "opacity"; value: 0 }
                        ParallelAnimation {
                            NumberAnimation { target: transcriptArea; property: "opacity"; to: 1; duration: 220; easing.type: Easing.OutCubic }
                            NumberAnimation { target: swapShift; property: "y"; to: 0; duration: 280; easing.type: Easing.OutCubic }
                        }
                    }
                    transform: Translate { id: swapShift }

                    // jump to the newest message
                    Rectangle {
                        objectName: "jumpToLatest"
                        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 12 }
                        width: 34; height: 34; radius: 17
                        color: jumpHover.hovered ? chat.hover : chat.surface
                        border.color: chat.border
                        opacity: !win.nearEnd && !backend.empty ? 1 : 0
                        visible: opacity > 0.01
                        scale: opacity > 0.5 ? 1 : 0.8
                        Behavior on opacity { NumberAnimation { duration: 180 } }
                        Behavior on scale { NumberAnimation { duration: 200; easing.type: Easing.OutBack } }
                        Icon { anchors.centerIn: parent; name: "arrow_down"; size: 16; color: chat.body }
                        HoverHandler { id: jumpHover; cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: win.scrollToEnd(true) }
                    }

                    // empty state + suggestions
                    Column {
                        id: emptyState
                        objectName: "emptyState"
                        anchors.centerIn: parent
                        anchors.verticalCenterOffset: backend.empty ? -10 : 10
                        width: Math.min(parent.width - 48, 560)
                        spacing: 0
                        opacity: backend.empty ? 1 : 0
                        visible: opacity > 0.01
                        Behavior on opacity { NumberAnimation { duration: 260 } }
                        Behavior on anchors.verticalCenterOffset { NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
                        Rectangle {
                            anchors.horizontalCenter: parent.horizontalCenter
                            width: 58; height: 58; radius: 18
                            color: chat.surface
                            border.color: chat.border
                            Icon { anchors.centerIn: parent; name: "spark"; size: 28; color: chat.accent }
                        }
                        Item { width: 1; height: 22 }
                        Flow {
                            objectName: "suggestions"
                            anchors.horizontalCenter: parent.horizontalCenter
                            width: Math.min(parent.width, implicitW)
                            readonly property real implicitW: 3 * 160 + 2 * 8
                            spacing: 8
                            Repeater {
                                model: backend.suggestions
                                delegate: Rectangle {
                                    id: sug
                                    required property var modelData
                                    height: 34
                                    width: sugRow.implicitWidth + 28
                                    radius: 17
                                    color: sugHover.hovered ? chat.surface : "transparent"
                                    border.color: sugHover.hovered ? chat.focus : chat.border
                                    scale: sugTap.pressed ? 0.96 : 1
                                    Behavior on color { ColorAnimation { duration: 140 } }
                                    Behavior on border.color { ColorAnimation { duration: 140 } }
                                    Behavior on scale { NumberAnimation { duration: 110 } }
                                    Row {
                                        id: sugRow
                                        anchors.centerIn: parent
                                        spacing: 7
                                        Icon { name: sug.modelData.icon; size: 15; color: chat.secondary; anchors.verticalCenter: parent.verticalCenter }
                                        Text { text: sug.modelData.title; color: chat.secondary; font.pixelSize: 12; anchors.verticalCenter: parent.verticalCenter }
                                    }
                                    HoverHandler { id: sugHover; cursorShape: Qt.PointingHandCursor }
                                    TapHandler { id: sugTap; onTapped: backend.usePrompt(sug.modelData.prompt) }
                                }
                            }
                        }
                    }
                }

                // composer + footer
                Column {
                    id: composerArea
                    anchors { bottom: parent.bottom; bottomMargin: 12; horizontalCenter: parent.horizontalCenter }
                    width: mainArea.readable
                    spacing: 9
                    Composer {
                        id: composer
                        width: parent.width
                        onSendRequested: win.sendNow()
                        onAttachRequested: attachDialog.open()
                    }
                    RowLayout {
                        visible: !backend.canSave
                        width: parent.width
                        spacing: 6
                        Icon { name: "lock"; size: 11; color: chat.warn }
                        Text {
                            objectName: "privacyLabel"
                            Layout.fillWidth: true
                            text: backend.privacyText
                            color: chat.warn
                            font.pixelSize: 11
                            elide: Text.ElideRight
                        }
                    }
                }

                Toast {
                    id: toast
                    anchors { horizontalCenter: parent.horizontalCenter; bottom: composerArea.top; bottomMargin: 14 }
                }

                // Drag files or images from Explorer / the desktop onto the chat.
                DropArea {
                    id: fileDrop
                    objectName: "fileDrop"
                    anchors.fill: parent
                    onEntered: (drag) => {
                        if (drag.hasUrls) drag.accept(Qt.CopyAction)
                        else drag.accepted = false
                    }
                    onDropped: (drop) => {
                        if (!drop.hasUrls) return
                        backend.addAttachments(drop.urls)
                        drop.accept(Qt.CopyAction)
                        composer.focusInput()
                    }
                }
                Rectangle {
                    objectName: "dropOverlay"
                    anchors { fill: parent; margins: 14 }
                    radius: 18
                    color: Qt.rgba(0.07, 0.07, 0.08, 0.96)
                    border.color: chat.focus
                    border.width: 2
                    opacity: fileDrop.containsDrag ? 1 : 0
                    visible: opacity > 0.01
                    Behavior on opacity { NumberAnimation { duration: 160 } }
                    Column {
                        anchors.centerIn: parent
                        spacing: 10
                        scale: fileDrop.containsDrag ? 1 : 0.94
                        Behavior on scale { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                        Rectangle {
                            anchors.horizontalCenter: parent.horizontalCenter
                            width: 56; height: 56; radius: 16
                            color: chat.surface
                            border.color: chat.border
                            Icon { anchors.centerIn: parent; name: "clip"; size: 24; color: chat.text }
                        }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: "Drop to attach"
                            color: chat.text
                            font.pixelSize: 16
                            font.weight: Font.DemiBold
                        }
                    }
                }
            }

            // scrim behind the slide-over history
            Rectangle {
                anchors.fill: parent
                color: "#000000"
                opacity: win.compact && win.sidebarOpen ? 0.45 : 0
                visible: opacity > 0.01
                Behavior on opacity { NumberAnimation { duration: 220 } }
                TapHandler { onTapped: win.sidebarOpen = false }
            }

            Sidebar {
                id: sidebar
                width: 252
                anchors { top: parent.top; bottom: parent.bottom; topMargin: 10; bottomMargin: 10 }
                x: !win.compact || win.sidebarOpen ? 10 : -width - 20
                Behavior on x { NumberAnimation { duration: 280; easing.type: Easing.OutCubic } }
                border.color: win.compact ? chat.border : "transparent"
                onNewRequested: win.newConversation()
                onSwitchRequested: (id) => win.switchTo(id)
                onDeleteRequested: (id) => win.confirmDelete(id)
                onAboutRequested: dialog.inform("A quiet interface. Your own engine.", backend.aboutText)
            }
        }

        // Resize edges
        ResizeEdge { anchors { right: parent.right; top: parent.top; bottom: parent.bottom; topMargin: 36 } width: 5; edges: Qt.RightEdge; cursor: Qt.SizeHorCursor }
        ResizeEdge { anchors { left: parent.left; top: parent.top; bottom: parent.bottom; topMargin: 36 } width: 5; edges: Qt.LeftEdge; cursor: Qt.SizeHorCursor }
        ResizeEdge { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 5; edges: Qt.BottomEdge; cursor: Qt.SizeVerCursor }
        ResizeEdge { anchors { right: parent.right; bottom: parent.bottom } width: 14; height: 14; edges: Qt.RightEdge | Qt.BottomEdge; cursor: Qt.SizeFDiagCursor }

        // Active-panel glow ring
        Rectangle {
            id: glowRing
            objectName: "glowRing"
            anchors.fill: parent
            z: 1000
            radius: frame.radius
            color: "transparent"
            border.width: 2
            border.color: win.statusColor
            visible: win.activePanel
            Behavior on border.color { ColorAnimation { duration: 220 } }
            SequentialAnimation {
                running: win.glowPulse && glowRing.visible
                loops: Animation.Infinite
                OpacityAnimator { target: glowRing; from: 1; to: 0.45; duration: 1300; easing.type: Easing.InOutSine }
                OpacityAnimator { target: glowRing; from: 0.45; to: 1; duration: 1300; easing.type: Easing.InOutSine }
                onRunningChanged: if (!running) glowRing.opacity = 1
            }
        }
    }

    ChatDialog { id: dialog; objectName: "chatDialog" }

    // Right-click options for one message (Friday's reply or your own).
    Popup {
        id: messageMenu
        objectName: "messageMenu"
        property var info: ({})
        readonly property bool mine: (info.sender || "") === "user"
        readonly property bool hasSelection: (info.selected || "").length > 0
        readonly property bool hasImage: (info.imagePath || "").length > 0
        parent: Overlay.overlay
        width: 220
        padding: 6
        modal: false
        focus: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        transformOrigin: Popup.TopLeft
        enter: Transition {
            ParallelAnimation {
                NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 130 }
                NumberAnimation { property: "scale"; from: 0.94; to: 1; duration: 190; easing.type: Easing.OutCubic }
            }
        }
        exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 100 } }
        background: Rectangle { radius: 12; color: chat.surface; border.color: chat.border }
        contentItem: Column {
            spacing: 2
            MenuRow {
                objectName: "menuCopy"
                iconName: "copy"
                label: messageMenu.mine ? "Copy message" : "Copy reply"
                onTriggered: { messageMenu.close(); backend.copyMessage(messageMenu.info.index) }
            }
            MenuRow {
                objectName: "menuCopySelection"
                visible: messageMenu.hasSelection
                iconName: "select"
                label: "Copy selected text"
                onTriggered: { messageMenu.close(); backend.copyText(messageMenu.info.selected) }
            }
            MenuRow {
                objectName: "menuEdit"
                visible: messageMenu.mine
                iconName: "pen"
                label: "Edit in message box"
                onTriggered: { messageMenu.close(); composer.replaceText(messageMenu.info.content) }
            }
            MenuRow {
                objectName: "menuResend"
                visible: messageMenu.mine
                enabled: !backend.pending
                iconName: "arrow_up"
                label: "Send again"
                onTriggered: { messageMenu.close(); backend.resendMessage(messageMenu.info.index) }
            }
            MenuRow {
                objectName: "menuReadAloud"
                // past replies only -- the latest has its speaker button
                visible: !messageMenu.mine && messageMenu.info.isLast !== true
                readonly property bool speaking: backend.speakingIndex === messageMenu.info.index
                iconName: speaking ? "stop" : "speaker"
                label: speaking ? "Stop reading" : "Read aloud"
                onTriggered: { messageMenu.close(); backend.speakMessage(messageMenu.info.index) }
            }
            MenuRow {
                objectName: "menuRegenerate"
                visible: !messageMenu.mine && messageMenu.info.isLast === true
                enabled: !backend.pending
                iconName: "refresh"
                label: "Regenerate response"
                onTriggered: { messageMenu.close(); backend.regenerate() }
            }
            Rectangle { visible: messageMenu.hasImage; width: parent.width; height: 1; color: chat.border_soft }
            MenuRow {
                visible: messageMenu.hasImage
                iconName: "expand"
                label: "Open image"
                onTriggered: { messageMenu.close(); backend.openFile(messageMenu.info.imagePath) }
            }
            MenuRow {
                visible: messageMenu.hasImage
                iconName: "folder"
                label: "Show in folder"
                onTriggered: { messageMenu.close(); backend.revealFile(messageMenu.info.imagePath) }
            }
            MenuRow {
                visible: messageMenu.hasImage
                iconName: "image"
                label: "Copy image prompt"
                onTriggered: { messageMenu.close(); backend.copyPrompt(messageMenu.info.imagePrompt) }
            }
        }
    }

    FileDialog {
        id: attachDialog
        title: "Attach files or images"
        fileMode: FileDialog.OpenFiles
        nameFilters: ["All files (*)",
                      "Images (*.png *.jpg *.jpeg *.gif *.webp *.bmp *.tif *.tiff *.heic *.svg)",
                      "Documents (*.pdf *.docx *.doc *.odt *.rtf *.txt *.md *.epub)",
                      "Spreadsheets & slides (*.xlsx *.xls *.csv *.ods *.pptx *.ppt *.odp)",
                      "Audio & video (*.mp3 *.wav *.m4a *.ogg *.flac *.mp4 *.mov *.mkv *.webm *.avi)",
                      "Code (*.py *.js *.ts *.java *.c *.cpp *.cs *.go *.rs *.html *.css *.json *.xml *.yaml)"]
        onAccepted: backend.addAttachments(selectedFiles)
    }
    FileDialog {
        id: exportDialog
        title: "Export conversation"
        fileMode: FileDialog.SaveFile
        defaultSuffix: "txt"
        nameFilters: ["Text file (*.txt)"]
        onAccepted: backend.exportTo(selectedFile)
    }

    component ChromeButton: Rectangle {
        id: cb
        property string glyph
        property bool danger: false
        signal clicked()
        width: 34; height: 26; radius: 6
        color: cbHover.hovered ? (danger ? Qt.rgba(0.83, 0.61, 0.62, 0.22) : chat.hover) : "transparent"
        Behavior on color { ColorAnimation { duration: 120 } }
        Text { anchors.centerIn: parent; text: cb.glyph; color: cbHover.hovered && cb.danger ? theme.danger : chat.muted; font.pixelSize: 12 }
        HoverHandler { id: cbHover }
        TapHandler { onTapped: cb.clicked() }
    }

    component MenuRow: Rectangle {
        id: mr
        property string iconName
        property string label
        property bool danger: false
        signal triggered()
        width: 208
        height: 36
        radius: 8
        color: mrHover.hovered && enabled ? chat.hover : "transparent"
        opacity: enabled ? 1 : 0.5
        Behavior on color { ColorAnimation { duration: 120 } }
        Row {
            anchors { left: parent.left; leftMargin: 10; verticalCenter: parent.verticalCenter }
            spacing: 10
            Icon { name: mr.iconName; size: 15; color: mr.danger ? chat.error : chat.secondary; anchors.verticalCenter: parent.verticalCenter }
            Text { text: mr.label; color: mr.danger ? chat.error : chat.body; font.pixelSize: 12; anchors.verticalCenter: parent.verticalCenter }
        }
        HoverHandler { id: mrHover; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: if (mr.enabled) mr.triggered() }
    }

    component ResizeEdge: Item {
        property int edges
        property int cursor
        HoverHandler { cursorShape: parent.cursor }
        DragHandler { target: null; onActiveChanged: if (active) win.startSystemResize(parent.edges) }
    }
}
