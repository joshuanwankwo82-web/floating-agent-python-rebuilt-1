import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Friday's IDE window. `ide` is the Python controller (friday_ide/app.py).
ApplicationWindow {
    id: win
    objectName: "ideWindow"
    width: 1400
    height: 880
    visible: false
    color: "transparent"
    title: ide.state.title
    // Inside Friday: Qt.Tool = no taskbar button (same law as every panel).
    flags: (ide.state.agentControlled ? Qt.Tool : Qt.Window) | Qt.FramelessWindowHint
    font.family: ide.state.uiFamily
    font.pixelSize: 13

    readonly property var c: ide.colors
    readonly property var st: ide.state
    // No maximize button (same as the Chat panel); this only keeps the
    // edge-resize handles off if Friday's placement ever fills the screen.
    readonly property bool maximized: win.visibility === Window.Maximized || win.visibility === Window.FullScreen
    // computed in Python (IDEApp.status_border_color) -- one source of truth
    readonly property color statusColor: st.borderColor || c.border_hi

    palette.window: c.editor
    palette.windowText: c.fg
    palette.base: c.input
    palette.text: c.fg
    palette.button: c.accent_btn
    palette.buttonText: c.fg
    palette.highlight: c.sel
    palette.highlightedText: c.fg_bright
    palette.placeholderText: c.fg_faint
    palette.toolTipBase: c.panel
    palette.toolTipText: c.fg
    palette.mid: c.border
    palette.dark: c.border
    palette.light: c.hover

    function focusEditor() { editorArea.focusEditor() }

    // ---- open / hide / close: the Chat panel's animation, in QML --------
    // The window already sits at its real size; only `frame` animates
    // (Animators run on the render thread, so layouts never reflow).
    // Python (window_ops.py) starts these and is told when they end.
    property bool isClosing: false
    function reveal() {
        if (isClosing) return
        hideAnim.stop()
        openAnim.stop()
        frame.opacity = 0
        frame.scale = 0.97
        visible = true
        openAnim.start()
        raise()
        requestActivate()
    }
    function animatedHide() {
        if (isClosing) return
        openAnim.stop()
        if (!visible) { ide.call("_window_anim_done", ["hide"]); return }
        hideAnim.start()
    }
    function animatedClose() {
        if (isClosing) return
        isClosing = true
        openAnim.stop()
        hideAnim.stop()
        closeAnim.start()
    }
    function settle() {               // cancel: content fully shown, now
        openAnim.stop()
        hideAnim.stop()
        frame.opacity = 1
        frame.scale = 1
    }

    ParallelAnimation {
        id: openAnim
        OpacityAnimator { target: frame; from: 0; to: 1; duration: 200; easing.type: Easing.OutCubic }
        ScaleAnimator { target: frame; from: 0.97; to: 1; duration: 260; easing.type: Easing.OutCubic }
        onFinished: ide.call("_window_anim_done", ["open"])
    }
    SequentialAnimation {
        id: hideAnim
        ParallelAnimation {
            OpacityAnimator { target: frame; to: 0; duration: 150; easing.type: Easing.InCubic }
            ScaleAnimator { target: frame; to: 0.97; duration: 150; easing.type: Easing.InCubic }
        }
        ScriptAction { script: ide.call("_window_anim_done", ["hide"]) }
    }
    SequentialAnimation {
        id: closeAnim
        ParallelAnimation {
            OpacityAnimator { target: frame; to: 0; duration: 150; easing.type: Easing.InCubic }
            ScaleAnimator { target: frame; to: 0.97; duration: 150; easing.type: Easing.InCubic }
        }
        ScriptAction { script: ide.call("_window_anim_done", ["close"]) }
    }
    // Alt+F4 / the OS close: same guarded path as the X button and
    // File > Exit (unsaved-changes prompt first). destroy() marks the
    // state not-alive before closing, so that close goes straight through.
    onClosing: (close) => {
        if (ide.state.alive) {
            close.accepted = false
            ide.call("_human_requested_close", [])
        }
    }

    Connections {
        target: ide
        function onFocusEditorRequested() { win.focusEditor() }
        function onDialogRequested(kind, payload) { dialogs.open(kind, payload) }
    }

    // window-wide shortcuts, one per menu entry
    Instantiator {
        model: shortcutModel
        delegate: Shortcut {
            required property var modelData
            sequence: modelData.seq
            context: Qt.WindowShortcut
            onActivated: ide.invoke_menu(modelData.key)
        }
    }

    // Same window language as the Chat / Settings / Browser panels:
    // a rounded frame on `outside`, a 36 px title bar, then one inset
    // shell (radius 18) holding clearly separated rounded cards.
    Rectangle {
        id: frame
        objectName: "ideFrame"
        anchors.fill: parent
        anchors.margins: 1
        radius: 12
        color: c.outside
        border.color: c.border
        border.width: 1
        clip: true
        opacity: 0                   // reveal() animates it in
        scale: 0.97

        TitleBar {
            id: titleBar
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.margins: 1
            window: win
        }

        Rectangle {
            id: shell
            objectName: "ideShell"
            anchors.top: titleBar.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: statusBar.top
            anchors.leftMargin: 10
            anchors.rightMargin: 10
            radius: 18
            color: c.editor
            border.color: c.border_soft
            border.width: 1

            RowLayout {
                anchors.fill: parent
                anchors.margins: 8
                spacing: 0

                ActivityBar { Layout.fillHeight: true }
                Item { Layout.preferredWidth: 8 }

                SideBar {
                    id: sideBar
                    Layout.fillHeight: true
                    Layout.preferredWidth: sideW
                    visible: st.sidebarVisible
                    property int sideW: 268
                }
                Splitter {
                    Layout.fillHeight: true
                    visible: sideBar.visible
                    vertical: true
                    onMoved: (dx) => sideBar.sideW = Math.max(190, Math.min(560, sideBar.sideW + dx))
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    spacing: 0
                    EditorArea {
                        id: editorArea
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        visible: !(st.panelVisible && st.panelMaximized)
                    }
                    Splitter {
                        Layout.fillWidth: true
                        visible: bottomPanel.visible && !st.panelMaximized
                        vertical: false
                        onMoved: (dy) => bottomPanel.panelH = Math.max(120, Math.min(shell.height - 200, bottomPanel.panelH - dy))
                    }
                    BottomPanel {
                        id: bottomPanel
                        Layout.fillWidth: true
                        Layout.fillHeight: st.panelMaximized
                        Layout.preferredHeight: panelH
                        visible: st.panelVisible
                        property int panelH: 240
                    }
                }

                Item { Layout.preferredWidth: 8; visible: chatLoader.active }
                Loader {
                    id: chatLoader
                    Layout.fillHeight: true
                    Layout.preferredWidth: item ? item.panelW : 0
                    active: st.chatVisible && typeof chatModel !== "undefined"
                    visible: active
                    source: "ChatSidePanel.qml"
                }
            }
        }

        StatusBar {
            id: statusBar
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.leftMargin: 12
            anchors.rightMargin: 12
            anchors.bottomMargin: 2
        }

        // Friday's live status / active-panel glow around the window.
        Rectangle {
            id: glow
            anchors.fill: parent
            radius: frame.radius
            color: "transparent"
            border.width: st.glowThickness
            border.color: win.statusColor
            visible: st.agentControlled || st.activePanel || st.fridayState !== "idle"
                     || st.panelStatus === "working" || st.panelStatus === "waiting"
            Behavior on border.color { ColorAnimation { duration: 220 } }
            SequentialAnimation on opacity {
                running: glow.visible && st.activePanel && st.fridayState === "idle"
                         && st.panelStatus !== "working" && st.panelStatus !== "waiting"
                loops: Animation.Infinite
                NumberAnimation { from: 1.0; to: 0.78; duration: 1300; easing.type: Easing.InOutSine }
                NumberAnimation { from: 0.78; to: 1.0; duration: 1300; easing.type: Easing.InOutSine }
            }
        }

        Toast { anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 48 }
    }

    // edge resize (frameless)
    ResizeEdges { anchors.fill: parent; window: win; enabled: !win.maximized }

    Dialogs { id: dialogs; anchors.fill: parent }
}
