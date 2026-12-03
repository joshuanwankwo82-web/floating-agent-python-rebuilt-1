import QtQuick
import QtQuick.Controls.Basic
import QtWebEngine

// Friday's Browser panel: tabs in the title bar, a toolbar with the address
// bar, and Chromium pages underneath. You browse it like any browser; when
// Friday researches, he works in his own tab right here and the toolbar
// shows what he's doing. Inside Friday, `host` is the panel manager's
// adapter (friday_browser.BrowserPanel); standalone it is null.
ApplicationWindow {
    id: win
    width: 1240
    height: 800
    minimumWidth: 640
    minimumHeight: 420
    visible: false
    title: (backend.currentTab.title || "New tab") + " \u2014 Friday Browser"
    color: "transparent"
    flags: Qt.Tool | Qt.FramelessWindowHint
    font.family: "Segoe UI"

    property bool isClosing: false
    property bool pageFullScreen: false
    readonly property bool managed: typeof host !== "undefined" && host !== null
    readonly property bool canMinimize: managed
    property string hoveredLink: ""

    // Friday's active-panel glow (same rules as the other panels)
    property bool activePanel: false
    property string fridayState: "idle"
    property bool fridayError: false
    readonly property bool glowPulse: activePanel && fridayState === "idle"
    readonly property color statusColor:
        fridayState === "responding" && fridayError ? "#e74c3c"
        : (fridayState === "listening" || fridayState === "loading") ? "#3b82f6"
        : fridayState === "responding" ? "#2ecc71" : theme.accent
    readonly property color accentC: theme.accent

    signal finished()
    onClosing: (close) => {
        if (managed && !isClosing) {
            close.accepted = false
            host.requestClose()
            return
        }
        finished()
    }

    function requestMinimize() { if (managed) host.requestMinimize(); else animatedHide() }
    function requestClose() { if (managed) host.requestClose(); else animatedClose() }

    // -- views by tab id (new-window requests open straight into a tab) -------
    property var views: ({})
    function registerView(id, view) { views[id] = view }
    function unregisterView(id) { delete views[id] }
    function viewFor(id) { return views[id] || null }
    function currentView() { return viewFor(backend.currentTabId) }
    function focusPage() { const v = currentView(); if (v) v.forceActiveFocus() }
    function focusAddressSoon() { Qt.callLater(function() { address.focusAndSelect() }) }
    function zoom(action) { backend.tabCommand(backend.currentTabId, -1, action, "") }

    onPageFullScreenChanged: pageFullScreen ? showFullScreen() : showNormal()

    palette.window: theme.panel
    palette.windowText: theme.fg
    palette.base: theme.input
    palette.text: theme.fg
    palette.button: theme.panel
    palette.buttonText: theme.fg
    palette.highlight: theme.hover
    palette.highlightedText: theme.fg_bright
    palette.placeholderText: theme.fg_faint
    palette.mid: theme.border
    palette.dark: theme.border
    palette.light: theme.hover
    palette.toolTipBase: theme.editor
    palette.toolTipText: theme.fg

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

    Component.onCompleted: {
        profile = makeProfile()
        if (typeof startGeometry !== "undefined" && startGeometry.length === 4) {
            x = startGeometry[0]; y = startGeometry[1]
            width = startGeometry[2]; height = startGeometry[3]
        }
        visible = true
        openAnim.start()
        requestActivate()
        if (!(backend.currentTab.url || "").length) focusAddressSoon()
    }

    // One persistent profile: cookies and logins survive restarts.
    WebEngineProfilePrototype {
        id: profileProto
        storageName: "Friday"
        persistentStoragePath: profilePath
        cachePath: profilePath + "/cache"
        persistentCookiesPolicy: WebEngineProfile.AllowPersistentCookies
        httpCacheType: WebEngineProfile.DiskHttpCache
    }
    // made once the prototype is complete; the tabs wait for it (a page
    // can't change profile after it starts)
    property var profile: null
    function makeProfile() {
        const p = profileProto.instance()
        // a plain Chrome user agent: some sites turn "QtWebEngine" away
        p.httpUserAgent = p.httpUserAgent.replace(/\s*QtWebEngine\/[\d.]+/, "")
        return p
    }

    // -- shortcuts ---------------------------------------------------------------
    Shortcut { sequences: [StandardKey.AddTab, "Ctrl+T"]; onActivated: { backend.newTab("", true); win.focusAddressSoon() } }
    Shortcut { sequences: ["Ctrl+W", "Ctrl+F4"]; onActivated: backend.closeTab(backend.currentTabId) }
    Shortcut { sequences: ["Ctrl+L", "Alt+D", "F6"]; onActivated: address.focusAndSelect() }
    Shortcut { sequences: ["Ctrl+R", "F5"]; onActivated: backend.reload() }
    Shortcut { sequence: "Esc"; enabled: !!backend.currentTab.loading; onActivated: backend.stop() }
    Shortcut { sequence: "Alt+Left"; onActivated: backend.goBack() }
    Shortcut { sequence: "Alt+Right"; onActivated: backend.goForward() }
    Shortcut { sequences: ["Ctrl+Tab", "Ctrl+PgDown"]; onActivated: backend.cycle(1) }
    Shortcut { sequences: ["Ctrl+Shift+Tab", "Ctrl+PgUp"]; onActivated: backend.cycle(-1) }
    Shortcut { sequence: "Ctrl+H"; onActivated: historyDrawer.toggle() }
    Shortcut { sequences: ["Ctrl+=", "Ctrl++"]; onActivated: win.zoom("zoomIn") }
    Shortcut { sequence: "Ctrl+-"; onActivated: win.zoom("zoomOut") }
    Shortcut { sequence: "Ctrl+0"; onActivated: win.zoom("zoomReset") }
    Shortcut { sequence: "F11"; onActivated: win.visibility === Window.FullScreen ? win.showNormal() : win.showFullScreen() }

    // -- window chrome ------------------------------------------------------------
    Rectangle {
        id: frame
        anchors.fill: parent
        radius: win.pageFullScreen ? 0 : 12
        color: theme.editor
        border.color: theme.border
        border.width: win.pageFullScreen ? 0 : 1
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

        // Title bar: the tabs, then the window buttons.
        Rectangle {
            id: titlebar
            visible: !win.pageFullScreen
            anchors { left: parent.left; right: parent.right; top: parent.top }
            height: visible ? 42 : 0
            color: theme.panel
            radius: 12
            Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 12; color: theme.panel }

            DragHandler {
                target: null
                onActiveChanged: if (active) win.startSystemMove()
            }
            TapHandler {
                onDoubleTapped: win.visibility === Window.Maximized ? win.showNormal() : win.showMaximized()
            }

            TabStrip {
                id: tabStrip
                anchors { left: parent.left; leftMargin: 8; top: parent.top; bottom: parent.bottom; right: chromeButtons.left; rightMargin: 12 }
            }

            Row {
                id: chromeButtons
                anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter }
                spacing: 2
                ChromeButton { glyph: "\u2013"; visible: win.canMinimize; onClicked: win.requestMinimize() }
                ChromeButton { glyph: "\u2715"; danger: true; onClicked: win.requestClose() }
            }
        }

        // Toolbar: back / forward / reload, the address bar, Friday, history.
        Rectangle {
            id: toolbar
            visible: !win.pageFullScreen
            anchors { left: parent.left; right: parent.right; top: titlebar.bottom }
            height: visible ? 48 : 0
            color: theme.editor

            Row {
                id: navButtons
                anchors { left: parent.left; leftMargin: 10; verticalCenter: parent.verticalCenter }
                spacing: 2
                ToolButton2 { objectName: "backButton"; icon: "back"; enabled: !!backend.currentTab.canGoBack; tip: "Back (Alt+Left)"; onClicked: backend.goBack() }
                ToolButton2 { objectName: "forwardButton"; icon: "forward"; enabled: !!backend.currentTab.canGoForward; tip: "Forward (Alt+Right)"; onClicked: backend.goForward() }
                ToolButton2 {
                    objectName: "reloadButton"
                    icon: backend.currentTab.loading ? "stop" : "reload"
                    enabled: (backend.currentTab.url || "").length > 0
                    tip: backend.currentTab.loading ? "Stop (Esc)" : "Reload (Ctrl+R)"
                    onClicked: backend.currentTab.loading ? backend.stop() : backend.reload()
                }
            }

            AddressBar {
                id: address
                objectName: "addressBar"
                anchors { left: navButtons.right; leftMargin: 8; right: fridayBadge.left; rightMargin: fridayBadge.width > 0 ? 10 : 6; verticalCenter: parent.verticalCenter }
            }

            // "Friday is browsing" -- what he's doing right now.
            Rectangle {
                id: fridayBadge
                objectName: "fridayBadge"
                anchors { right: rightButtons.left; rightMargin: backend.fridayActive ? 8 : 0; verticalCenter: parent.verticalCenter }
                height: 32
                radius: 16
                width: backend.fridayActive ? Math.min(badgeRow.implicitWidth + 18, 370) : 0
                opacity: backend.fridayActive ? 1 : 0
                visible: width > 1
                clip: true
                color: Qt.rgba(win.accentC.r, win.accentC.g, win.accentC.b, 0.14)
                border.width: 1
                border.color: Qt.rgba(win.accentC.r, win.accentC.g, win.accentC.b, 0.45)
                Behavior on width { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
                Behavior on opacity { NumberAnimation { duration: 200 } }
                Row {
                    id: badgeRow
                    anchors { left: parent.left; leftMargin: 12; verticalCenter: parent.verticalCenter }
                    spacing: 8
                    Item {
                        width: 14; height: 14
                        anchors.verticalCenter: parent.verticalCenter
                        Icon {
                            anchors.centerIn: parent; name: "spark"; size: 14; color: theme.accent
                            SequentialAnimation on scale {
                                running: backend.fridayActive
                                loops: Animation.Infinite
                                NumberAnimation { from: 0.8; to: 1.15; duration: 650; easing.type: Easing.InOutSine }
                                NumberAnimation { from: 1.15; to: 0.8; duration: 650; easing.type: Easing.InOutSine }
                            }
                        }
                    }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        text: "Friday is browsing"
                        color: theme.fg
                        font.pixelSize: 12
                        font.bold: true
                    }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        width: Math.min(implicitWidth, 150)
                        visible: backend.fridayAction.length > 0
                        text: "\u00b7  " + backend.fridayAction
                        color: theme.fg_dim
                        font.pixelSize: 12
                        elide: Text.ElideRight
                    }
                    // Stop: the user takes the wheel back
                    Rectangle {
                        objectName: "fridayStopButton"
                        anchors.verticalCenter: parent.verticalCenter
                        width: 20; height: 20; radius: 10
                        color: stopMouse.containsMouse ? Qt.rgba(win.accentC.r, win.accentC.g, win.accentC.b, 0.30) : "transparent"
                        Icon { anchors.centerIn: parent; name: "x"; size: 11; color: stopMouse.containsMouse ? theme.fg_bright : theme.fg_dim }
                        MouseArea {
                            id: stopMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: backend.stopFriday()
                            ToolTip.visible: containsMouse
                            ToolTip.delay: 500
                            ToolTip.text: "Stop Friday"
                        }
                    }
                }
            }

            Row {
                id: rightButtons
                anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter }
                spacing: 2
                ToolButton2 { objectName: "historyButton"; icon: "history"; checked: historyDrawer.shown; tip: "History (Ctrl+H)"; onClicked: historyDrawer.toggle() }
            }

            Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 1; color: theme.border_soft }

            // load progress
            Rectangle {
                id: progress
                anchors { left: parent.left; bottom: parent.bottom }
                height: 2
                color: theme.accent
                readonly property bool active: !!backend.currentTab.loading
                width: active ? parent.width * Math.max(0.08, (backend.currentTab.progress || 0) / 100) : (opacity > 0 ? parent.width : 0)
                opacity: active ? 1 : 0
                Behavior on width { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                Behavior on opacity { NumberAnimation { duration: 350 } }
            }
        }

        // "Friday needs you to sign in" (browser_login hands over to the user)
        LoginBar {
            id: loginBar
            anchors { left: parent.left; right: parent.right; top: toolbar.bottom }
        }

        // The pages.
        Item {
            id: content
            anchors { left: parent.left; right: parent.right; top: loginBar.bottom; bottom: parent.bottom }
            anchors.margins: win.pageFullScreen ? 0 : 1
            anchors.topMargin: 0
            clip: true

            Repeater {
                id: tabViews
                model: win.profile ? backend.tabs : null
                delegate: BrowserTab {
                    required property int index
                    width: content.width
                    height: content.height
                    profile: win.profile
                    visible: tabId === backend.currentTabId
                    onLinkHovered: (url) => { if (visible) win.hoveredLink = url }
                }
            }

            NewTabPage {
                id: newTabPage
                objectName: "newTabPage"
                anchors.fill: parent
                visible: !(backend.currentTab.url || "").length && !backend.currentTab.loading
            }

            // Friday's glow around the page while he works in it
            Rectangle {
                id: fridayGlow
                objectName: "fridayGlow"
                anchors.fill: parent
                color: "transparent"
                border.width: 2
                border.color: theme.accent
                radius: 0
                visible: opacity > 0.01
                opacity: backend.fridayActive && backend.currentTabId === backend.fridayTabId ? 0.85 : 0
                Behavior on opacity { NumberAnimation { duration: 300 } }
                SequentialAnimation on border.width {
                    running: fridayGlow.visible
                    loops: Animation.Infinite
                    NumberAnimation { from: 2; to: 3; duration: 800; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 3; to: 2; duration: 800; easing.type: Easing.InOutSine }
                }
            }

            // link under the pointer
            Rectangle {
                anchors { left: parent.left; bottom: parent.bottom; margins: 6 }
                visible: opacity > 0.01
                opacity: win.hoveredLink.length ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 120 } }
                width: Math.min(linkText.implicitWidth + 16, content.width * 0.6)
                height: 24
                radius: 6
                color: theme.panel
                border.color: theme.border
                Text {
                    id: linkText
                    anchors { fill: parent; leftMargin: 8; rightMargin: 8 }
                    verticalAlignment: Text.AlignVCenter
                    text: win.hoveredLink
                    color: theme.fg_dim
                    font.pixelSize: 11
                    elide: Text.ElideMiddle
                }
            }

            HistoryDrawer { id: historyDrawer; objectName: "historyDrawer"; anchors.fill: parent }

            // toast
            Rectangle {
                id: toast
                property string message: ""
                anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 24 }
                width: toastText.implicitWidth + 28; height: 34; radius: 17
                color: theme.fg
                opacity: 0
                visible: opacity > 0.01
                Text { id: toastText; anchors.centerIn: parent; text: toast.message; color: theme.editor; font.pixelSize: 12 }
                SequentialAnimation {
                    id: toastAnim
                    NumberAnimation { target: toast; property: "opacity"; to: 1; duration: 160 }
                    PauseAnimation { duration: 2200 }
                    NumberAnimation { target: toast; property: "opacity"; to: 0; duration: 300 }
                }
                Connections {
                    target: backend
                    function onToast(message) { toast.message = message; toastAnim.restart() }
                    function onFocusAddress() { address.focusAndSelect() }
                }
            }
        }

        // Resize edges.
        ResizeEdge { anchors { right: parent.right; top: parent.top; bottom: parent.bottom; topMargin: 42 } width: 5; edges: Qt.RightEdge; cursor: Qt.SizeHorCursor }
        ResizeEdge { anchors { left: parent.left; top: parent.top; bottom: parent.bottom; topMargin: 42 } width: 5; edges: Qt.LeftEdge; cursor: Qt.SizeHorCursor }
        ResizeEdge { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 5; edges: Qt.BottomEdge; cursor: Qt.SizeVerCursor }
        ResizeEdge { anchors { right: parent.right; bottom: parent.bottom } width: 14; height: 14; edges: Qt.RightEdge | Qt.BottomEdge; cursor: Qt.SizeFDiagCursor }

        // Active-panel glow ring.
        Rectangle {
            id: glowRing
            objectName: "glowRing"
            anchors.fill: parent
            z: 1000
            radius: frame.radius
            color: "transparent"
            border.width: 2
            border.color: win.statusColor
            visible: win.activePanel && !win.pageFullScreen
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

    component ChromeButton: Rectangle {
        id: cb
        property string glyph
        property bool danger: false
        signal clicked()
        width: 34; height: 26; radius: 6
        color: cbHover.hovered ? (danger ? Qt.rgba(0.83, 0.61, 0.62, 0.22) : theme.hover) : "transparent"
        Behavior on color { ColorAnimation { duration: 120 } }
        Text { anchors.centerIn: parent; text: cb.glyph; color: cbHover.hovered && cb.danger ? theme.danger : theme.fg_dim; font.pixelSize: 12 }
        HoverHandler { id: cbHover }
        TapHandler { onTapped: cb.clicked() }
    }

    component ToolButton2: Rectangle {
        id: tb
        property string icon
        property string tip: ""
        property bool checked: false
        signal clicked()
        width: 32; height: 32; radius: 16
        color: !enabled ? "transparent" : (tbTap.pressed ? theme.border : (tbHover.hovered || checked ? theme.hover : "transparent"))
        Behavior on color { ColorAnimation { duration: 110 } }
        Icon { anchors.centerIn: parent; name: tb.icon; size: 17; color: tb.enabled ? theme.fg : theme.fg_faint; opacity: tb.enabled ? 1 : 0.5 }
        HoverHandler { id: tbHover }
        TapHandler { id: tbTap; enabled: tb.enabled; onTapped: tb.clicked() }
        ToolTip.visible: tbHover.hovered && tip.length > 0
        ToolTip.delay: 650
        ToolTip.text: tip
    }

    component ResizeEdge: Item {
        property int edges
        property int cursor
        HoverHandler { cursorShape: parent.cursor }
        DragHandler {
            target: null
            onActiveChanged: if (active) win.startSystemResize(parent.edges)
        }
    }
}
