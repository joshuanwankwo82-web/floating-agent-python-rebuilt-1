import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Friday's To-do panel in Qt Quick. Same chrome, open/close animation,
// active-panel glow and theme as Settings and Chat. Inside Friday, `host` is
// the panel manager's adapter (todo_panel.TodoPanel); standalone it is null.
ApplicationWindow {
    id: win
    width: 960
    height: 660
    minimumWidth: 680
    minimumHeight: 460
    visible: false
    title: "To-do"
    color: "transparent"
    flags: Qt.Tool | Qt.FramelessWindowHint
    font.family: "Segoe UI"

    property bool isClosing: false
    readonly property bool managed: typeof host !== "undefined" && host !== null
    readonly property bool canMinimize: managed
    property int selectedTask: -1
    readonly property bool editorOpen: selectedTask >= 0
    readonly property bool boardMode: backend.layout === "board"
    readonly property alias overlayHost: frame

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

    // ---- helpers the pieces share ---------------------------------------------
    function priorityColor(p) {
        return p === "high" ? theme.danger : p === "medium" ? theme.warn
             : p === "low" ? theme.success : theme.fg_dim
    }
    function priorityItems(cur) {
        return [
            { id: "high", label: "High", icon: "flag", tint: theme.danger, checked: cur === "high" },
            { id: "medium", label: "Medium", icon: "flag", tint: theme.warn, checked: cur === "medium" },
            { id: "low", label: "Low", icon: "flag", tint: theme.success, checked: cur === "low" },
            { id: "none", label: "No priority", icon: "x", checked: cur === "" }
        ]
    }
    function listItems(cur) {
        var out = []
        var ls = backend.lists
        for (var i = 0; i < ls.length; i++)
            out.push({ id: ls[i].id, label: ls[i].name, icon: "list", checked: ls[i].id === cur })
        return out
    }
    function listName(id) {
        var ls = backend.lists
        for (var i = 0; i < ls.length; i++) if (ls[i].id === id) return ls[i].name
        return ""
    }
    function openTask(id, focusSubtask) {
        selectedTask = id
        editor.load(id, !!focusSubtask)
    }
    function closeEditor() {
        editor.commitTitle()
        editor.commitNotes()
        selectedTask = -1
        editor.taskId = -1
    }
    function toast(msg) { toaster.show(msg, "", null) }
    function askConfirm(t, m, ok, danger, cb) { confirm.ask(t, m, ok, danger, cb) }
    function deleteWithUndo(id, text) {
        var snap = backend.snapshot(id)
        if (selectedTask === id) closeEditor()
        backend.deleteTask(id)
        toaster.show("Deleted \u201c" + text + "\u201d", "Undo", function () { backend.restore(snap) })
    }
    function openRowMenu(id, item, px, py) {
        rowMenu.taskId = id
        var t = backend.task(id)
        var col = t.column || "todo"
        var moves = t.isSubtask ? [] : [
            { id: "col:todo", label: "To do", icon: "inbox", checked: col === "todo" },
            { id: "col:doing", label: "In progress", icon: "progress", tint: theme.warn, checked: col === "doing" },
            { id: "col:done", label: "Done", icon: "done_all", tint: theme.success, checked: col === "done" }
        ]
        rowMenu.items = [
            { id: "open", label: "Open details", icon: "pen" }].concat(moves).concat([
            { id: "today", label: "Due today", icon: "sun" },
            { id: "tomorrow", label: "Due tomorrow", icon: "calendar" },
            { id: "nodate", label: "Remove due date", icon: "x" },
            { id: "high", label: "High priority", icon: "flag", tint: theme.danger, checked: t.priority === "high" },
            { id: "medium", label: "Medium priority", icon: "flag", tint: theme.warn, checked: t.priority === "medium" },
            { id: "low", label: "Low priority", icon: "flag", tint: theme.success, checked: t.priority === "low" },
            { id: "delete", label: "Delete", icon: "trash", danger: true }
        ])
        rowMenu.taskText = t.text || ""
        rowMenu.openAt(item, px, py)
    }

    Component.onCompleted: {
        if (typeof startGeometry !== "undefined" && startGeometry.length === 4) {
            x = startGeometry[0]; y = startGeometry[1]
            width = startGeometry[2]; height = startGeometry[3]
        }
        visible = true
        openAnim.start()
        requestActivate()
    }

    Connections {
        target: backend
        function onTaskAdded(id) {
            Qt.callLater(function () {
                if (win.boardMode) { board.reveal(id); return }
                var row = backend.rows.rowOfTask(id)
                if (row >= 0) taskList.positionViewAtIndex(row, ListView.Contain)
            })
        }
        function onViewChanged() { if (win.editorOpen) win.closeEditor() }
    }

    Shortcut { sequence: "Ctrl+N"; onActivated: addBar.focusInput() }
    Shortcut { sequence: "Ctrl+F"; onActivated: sidebar.focusSearch() }
    Shortcut { sequence: "Ctrl+B"; onActivated: backend.setLayout(win.boardMode ? "list" : "board") }
    Shortcut { sequence: "Escape"; enabled: win.editorOpen; onActivated: win.closeEditor() }

    // ---- window chrome -----------------------------------------------------------
    Rectangle {
        id: frame
        anchors.fill: parent
        radius: 12
        color: theme.editor
        border.color: theme.border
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
        Rectangle {
            id: titlebar
            anchors { left: parent.left; right: parent.right; top: parent.top }
            height: 38
            color: theme.panel
            radius: 12
            Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 12; color: theme.panel }
            Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 1; color: theme.border_soft }

            DragHandler {
                target: null
                onActiveChanged: if (active) win.startSystemMove()
            }
            TapHandler {
                onDoubleTapped: win.visibility === Window.Maximized ? win.showNormal() : win.showMaximized()
            }

            Row {
                anchors { left: parent.left; leftMargin: 14; verticalCenter: parent.verticalCenter }
                spacing: 8
                Icon { name: "done_all"; size: 15; color: theme.fg; anchors.verticalCenter: parent.verticalCenter }
                Text {
                    objectName: "windowTitle"
                    text: "To-do \u2014 " + backend.viewTitle
                    color: theme.fg
                    font.pixelSize: 12
                    font.bold: true
                    anchors.verticalCenter: parent.verticalCenter
                }
            }

            Row {
                anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter }
                spacing: 2
                ChromeButton { glyph: "\u2013"; visible: win.canMinimize; onClicked: win.requestMinimize() }
                ChromeButton { glyph: "\u2715"; danger: true; onClicked: win.requestClose() }
            }
        }

        // ---- body ------------------------------------------------------------------
        Sidebar {
            id: sidebar
            anchors { left: parent.left; top: titlebar.bottom; bottom: parent.bottom }
            width: win.width < 820 ? 196 : 228
            confirm: confirm
            menuHost: frame
        }

        Item {
            id: content
            anchors { left: sidebar.right; right: parent.right; top: titlebar.bottom; bottom: parent.bottom }

            Item {
                id: main
                // the list makes room for the details drawer; the board keeps
                // its width and the drawer slides over it
                anchors { left: parent.left; top: parent.top; bottom: parent.bottom; right: win.boardMode ? parent.right : editor.left }

                // header
                Item {
                    id: header
                    anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: 24; rightMargin: 20; topMargin: 18 }
                    height: 56
                    readonly property bool compact: width < 520
                    Column {
                        anchors { left: parent.left; right: tools.left; rightMargin: 12; verticalCenter: parent.verticalCenter }
                        spacing: 2
                        Text {
                            objectName: "viewTitle"
                            width: parent.width
                            text: backend.viewTitle
                            elide: Text.ElideRight
                            color: theme.fg_bright
                            font.pixelSize: 24
                            font.bold: true
                        }
                        Text {
                            objectName: "viewSubtitle"
                            width: parent.width
                            text: backend.viewSubtitle
                            elide: Text.ElideRight
                            color: theme.fg_dim
                            font.pixelSize: 13
                        }
                    }
                    Row {
                        id: tools
                        anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                        spacing: 8
                        // Board / List
                        Rectangle {
                            id: layoutSwitch
                            objectName: "layoutSwitch"
                            width: 68; height: 30; radius: 15
                            color: theme.panel
                            border.color: theme.border
                            Rectangle {
                                y: 3; width: 30; height: 24; radius: 12
                                x: win.boardMode ? 3 : 35
                                color: theme.accent
                                Behavior on x { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                            }
                            Row {
                                anchors.fill: parent
                                anchors.margins: 3
                                spacing: 2
                                Repeater {
                                    model: [["board", "Board (Ctrl+B)"], ["list", "List (Ctrl+B)"]]
                                    delegate: Item {
                                        id: lsItem
                                        required property var modelData
                                        objectName: "layout_" + modelData[0]
                                        width: 30; height: 24
                                        Icon {
                                            anchors.centerIn: parent
                                            name: lsItem.modelData[0]
                                            size: 15
                                            color: backend.layout === lsItem.modelData[0] ? theme.editor : theme.fg_dim
                                            Behavior on color { ColorAnimation { duration: 200 } }
                                        }
                                        HoverHandler { id: lsHov; cursorShape: Qt.PointingHandCursor }
                                        TapHandler { onTapped: backend.setLayout(lsItem.modelData[0]) }
                                        ToolTip.visible: lsHov.hovered
                                        ToolTip.delay: 600
                                        ToolTip.text: lsItem.modelData[1]
                                    }
                                }
                            }
                        }
                        Chip {
                            objectName: "clearCompleted"
                            visible: !win.boardMode && backend.doneInView > 0 && (backend.view === "completed" || backend.show !== "active")
                            iconName: "sweep"
                            label: header.compact ? "" : "Clear " + backend.doneInView + " done"
                            onClicked: {
                                var n = backend.doneInView
                                confirm.ask("Clear completed tasks?",
                                            n + " completed task" + (n === 1 ? "" : "s") + " will be deleted.",
                                            "Clear", true, function () { backend.clearCompleted() })
                            }
                        }
                        // Active / Done / All
                        Rectangle {
                            id: seg
                            objectName: "filterSwitch"
                            visible: !win.boardMode && backend.canFilter
                            width: header.compact ? 168 : 210; height: 30; radius: 15
                            Behavior on width { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
                            color: theme.panel
                            border.color: theme.border
                            readonly property var opts: ["active", "done", "all"]
                            readonly property int idx: Math.max(0, opts.indexOf(backend.show))
                            Rectangle {
                                y: 3; height: parent.height - 6
                                width: (parent.width - 6) / 3
                                x: 3 + seg.idx * width
                                radius: 12
                                color: theme.accent
                                Behavior on x { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } }
                            }
                            Row {
                                anchors.fill: parent
                                anchors.margins: 3
                                Repeater {
                                    model: [["active", "Active"], ["done", "Done"], ["all", "All"]]
                                    delegate: Item {
                                        required property var modelData
                                        width: (seg.width - 6) / 3; height: seg.height - 6
                                        Text {
                                            anchors.centerIn: parent
                                            text: modelData[1]
                                            font.pixelSize: 12
                                            font.bold: true
                                            color: backend.show === modelData[0] ? theme.editor : theme.fg_dim
                                            Behavior on color { ColorAnimation { duration: 200 } }
                                        }
                                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                                        TapHandler { onTapped: backend.setShow(modelData[0]) }
                                    }
                                }
                            }
                        }
                    }
                }

                AddBar {
                    id: addBar
                    ui: win
                    visible: backend.view !== "completed"
                    anchors { left: parent.left; right: parent.right; top: header.bottom; leftMargin: 20; rightMargin: 20; topMargin: 12 }
                }

                Board {
                    id: board
                    ui: win
                    visible: win.boardMode
                    anchors { left: parent.left; right: parent.right; top: addBar.visible ? addBar.bottom : header.bottom; bottom: parent.bottom; topMargin: 8 }
                }

                ListView {
                    id: taskList
                    objectName: "taskList"
                    visible: !win.boardMode
                    anchors { left: parent.left; right: parent.right; top: addBar.visible ? addBar.bottom : header.bottom; bottom: parent.bottom; topMargin: 8 }
                    clip: true
                    model: backend.rows
                    boundsBehavior: Flickable.StopAtBounds
                    bottomMargin: 24
                    cacheBuffer: 400
                    reuseItems: false
                    ScrollBar.vertical: ScrollBar { policy: taskList.contentHeight > taskList.height ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff }
                    delegate: TaskRow { ui: win }

                    add: Transition {
                        ParallelAnimation {
                            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 220; easing.type: Easing.OutCubic }
                            NumberAnimation { property: "x"; from: -16; to: 0; duration: 260; easing.type: Easing.OutCubic }
                        }
                    }
                    remove: Transition {
                        ParallelAnimation {
                            NumberAnimation { property: "opacity"; to: 0; duration: 180 }
                            NumberAnimation { property: "x"; to: 24; duration: 200; easing.type: Easing.InCubic }
                        }
                    }
                    displaced: Transition {
                        NumberAnimation { properties: "x,y"; duration: 240; easing.type: Easing.OutCubic }
                    }
                    addDisplaced: Transition {
                        NumberAnimation { properties: "x,y"; duration: 240; easing.type: Easing.OutCubic }
                    }
                    removeDisplaced: Transition {
                        NumberAnimation { properties: "x,y"; duration: 240; easing.type: Easing.OutCubic }
                    }
                }

                // empty state
                Column {
                    objectName: "emptyState"
                    visible: !win.boardMode && taskList.count === 0
                    anchors { horizontalCenter: taskList.horizontalCenter; verticalCenter: taskList.verticalCenter; verticalCenterOffset: -20 }
                    spacing: 10
                    width: Math.min(320, taskList.width - 40)
                    Rectangle {
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: 64; height: 64; radius: 32
                        color: theme.panel
                        border.color: theme.border
                        Icon {
                            anchors.centerIn: parent
                            name: backend.search.length ? "search" : backend.view === "today" ? "sun"
                                : backend.view === "planned" ? "calendar" : "done_all"
                            size: 28; color: theme.fg_dim
                        }
                    }
                    Text {
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        text: backend.search.length ? "No tasks match \u201c" + backend.search + "\u201d"
                            : backend.view === "today" ? "Nothing due today"
                            : backend.view === "planned" ? "No dated tasks"
                            : backend.view === "completed" ? "Nothing completed yet"
                            : backend.show === "done" ? "Nothing done here yet"
                            : backend.view === "all" ? "No tasks yet" : "All clear"
                        color: theme.fg_dim
                        font.pixelSize: 14
                        font.bold: true
                        wrapMode: Text.WordWrap
                    }
                }
            }

            // shadow where the drawer overlaps the board
            Rectangle {
                visible: win.boardMode && editor.visible
                anchors { right: editor.left; top: parent.top; bottom: parent.bottom }
                width: 16
                z: 2
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "transparent" }
                    GradientStop { position: 1; color: Qt.rgba(0, 0, 0, 0.16) }
                }
            }

            TaskEditor {
                id: editor
                ui: win
                z: 3
                anchors { top: parent.top; bottom: parent.bottom; right: parent.right }
                width: win.editorOpen ? Math.min(360, Math.max(300, content.width * 0.42)) : 0
                visible: width > 1
                // fading as it closes also keeps Qt's software renderer from
                // leaving the right-anchored header icons behind as stale pixels
                opacity: win.editorOpen ? 1 : 0
                Behavior on width { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } }
                Behavior on opacity { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
            }

            Toast { id: toaster }
        }

        // Resize edges and grip.
        ResizeEdge { anchors { right: parent.right; top: parent.top; bottom: parent.bottom; topMargin: 38 } width: 5; edges: Qt.RightEdge; cursor: Qt.SizeHorCursor }
        ResizeEdge { anchors { left: parent.left; top: parent.top; bottom: parent.bottom; topMargin: 38 } width: 5; edges: Qt.LeftEdge; cursor: Qt.SizeHorCursor }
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

    ConfirmDialog { id: confirm }

    PopupMenu {
        id: rowMenu
        objectName: "rowMenu"
        parent: frame
        property int taskId: -1
        property string taskText: ""
        onPicked: (id) => {
            var tid = rowMenu.taskId
            if (id === "open") win.openTask(tid, false)
            else if (id === "today") backend.setDue(tid, backend.todayIso(), "")
            else if (id === "tomorrow") backend.setDue(tid, backend.shiftDate("", 1), "")
            else if (id === "nodate") backend.setDue(tid, "", "")
            else if (id === "delete") win.deleteWithUndo(tid, rowMenu.taskText)
            else if (id.indexOf("col:") === 0) {
                var err = backend.setColumn(tid, id.slice(4))
                if (err.length) win.toast(err)
            }
            else backend.setPriority(tid, id)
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
