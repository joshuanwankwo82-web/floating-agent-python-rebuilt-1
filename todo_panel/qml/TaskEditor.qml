import QtQuick
import QtQuick.Controls.Basic

// The details drawer on the right: title, due date + time, reminder,
// priority, list, subtasks and notes. Every change saves at once.
Rectangle {
    id: ed
    property var ui
    property int taskId: -1
    property var info: ({})
    readonly property bool loaded: taskId >= 0 && info.id !== undefined
    objectName: "taskEditor"
    color: theme.panel
    clip: true

    function load(id, focusSubtask) {
        taskId = id
        reload()
        if (focusSubtask) Qt.callLater(function () { subField.forceActiveFocus() })
    }
    function reload() {
        if (taskId < 0) { info = ({}); return }
        var d = backend.task(taskId)
        if (d.id === undefined) { info = ({}); taskId = -1; ui.closeEditor(); return }
        info = d
        if (!titleField.activeFocus) titleField.text = d.text
        if (!notesField.activeFocus) notesField.text = d.notes
    }
    function commitTitle() {
        if (!loaded) return
        var t = titleField.text.trim()
        if (!t.length) { titleField.text = info.text; return }
        if (t !== info.text) {
            var err = backend.rename(taskId, t)
            if (err.length) ui.toast(err)
        }
    }
    function commitNotes() {
        if (loaded && notesField.text !== info.notes) backend.setNotes(taskId, notesField.text)
    }
    function alpha(c, a) { var k = Qt.lighter(c, 1.0); return Qt.rgba(k.r, k.g, k.b, a) }

    Connections {
        target: backend
        function onDataChanged() { if (ed.taskId >= 0) ed.reload() }
    }
    Timer { id: notesSave; interval: 700; onTriggered: ed.commitNotes() }

    Rectangle { anchors { left: parent.left; top: parent.top; bottom: parent.bottom } width: 1; color: theme.border_soft }

    // header
    Item {
        id: head
        anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: 1 }
        height: 46
        Text {
            anchors { left: parent.left; leftMargin: 18; verticalCenter: parent.verticalCenter }
            text: ed.info.isSubtask ? "Subtask" : "Task"
            color: theme.fg_dim
            font.pixelSize: 12
            font.bold: true
            font.letterSpacing: 0.6
        }
        Row {
            anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter }
            spacing: 2
            IconButton {
                objectName: "editorDelete"
                iconName: "trash"; danger: true; tip: "Delete task"
                onClicked: { var id = ed.taskId, t = ed.info.text; ed.ui.closeEditor(); ed.ui.deleteWithUndo(id, t) }
            }
            IconButton { objectName: "editorClose"; iconName: "x"; tip: "Close (Esc)"; onClicked: ed.ui.closeEditor() }
        }
    }

    Flickable {
        id: flick
        anchors { left: parent.left; right: parent.right; top: head.bottom; bottom: foot.top; leftMargin: 1 }
        contentHeight: body.implicitHeight + 20
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: flick.contentHeight > flick.height ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff }

        Column {
            id: body
            x: 18
            width: ed.width - 37
            spacing: 14

            // done + title
            Item {
                width: parent.width
                height: Math.max(28, titleField.implicitHeight)
                Rectangle {
                    id: box
                    width: 22; height: 22; radius: 11
                    y: 4
                    color: ed.info.done ? theme.accent : "transparent"
                    border.width: ed.info.done ? 0 : 2
                    border.color: ed.info.priority ? ed.ui.priorityColor(ed.info.priority) : theme.fg_faint
                    Behavior on color { ColorAnimation { duration: 150 } }
                    Icon { anchors.centerIn: parent; name: "check"; size: 15; weight: 2.8; color: theme.editor; visible: !!ed.info.done }
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                    TapHandler { gesturePolicy: TapHandler.ReleaseWithinBounds; onTapped: backend.toggleDone(ed.taskId) }
                }
                TextArea {
                    id: titleField
                    objectName: "editorTitle"
                    anchors { left: box.right; leftMargin: 10; right: parent.right }
                    wrapMode: TextEdit.Wrap
                    color: ed.info.done ? theme.fg_faint : theme.fg_bright
                    font.pixelSize: 17
                    font.bold: true
                    font.strikeout: !!ed.info.done
                    selectByMouse: true
                    padding: 2
                    background: Rectangle {
                        radius: 6
                        color: titleField.activeFocus ? theme.input : "transparent"
                        border.color: titleField.activeFocus ? theme.accent : "transparent"
                    }
                    Keys.onReturnPressed: (e) => { e.accepted = true; ed.commitTitle(); titleField.focus = false }
                    Keys.onEscapePressed: { titleField.text = ed.info.text; titleField.focus = false }
                    onActiveFocusChanged: if (!activeFocus) ed.commitTitle()
                }
            }

            // status = board column
            Rectangle {
                id: statusSeg
                objectName: "editorStatus"
                visible: !ed.info.isSubtask
                width: parent.width
                height: 32
                radius: 16
                color: theme.editor
                border.color: theme.border
                readonly property var opts: ["todo", "doing", "done"]
                readonly property int idx: Math.max(0, opts.indexOf(ed.info.column || "todo"))
                Rectangle {
                    y: 3
                    height: parent.height - 6
                    width: (parent.width - 6) / 3
                    x: 3 + statusSeg.idx * width
                    radius: 13
                    color: statusSeg.idx === 1 ? theme.warn : statusSeg.idx === 2 ? theme.success : theme.accent
                    Behavior on x { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                    Behavior on color { ColorAnimation { duration: 200 } }
                }
                Row {
                    anchors.fill: parent
                    anchors.margins: 3
                    Repeater {
                        model: [["todo", "To do"], ["doing", "In progress"], ["done", "Done"]]
                        delegate: Item {
                            id: stItem
                            required property var modelData
                            required property int index
                            objectName: "status_" + modelData[0]
                            width: (statusSeg.width - 6) / 3
                            height: statusSeg.height - 6
                            Text {
                                anchors.centerIn: parent
                                text: stItem.modelData[1]
                                font.pixelSize: 12
                                font.bold: true
                                color: statusSeg.idx === stItem.index ? theme.editor : theme.fg_dim
                                Behavior on color { ColorAnimation { duration: 200 } }
                            }
                            HoverHandler { cursorShape: Qt.PointingHandCursor }
                            TapHandler {
                                gesturePolicy: TapHandler.ReleaseWithinBounds
                                onTapped: {
                                    var err = backend.setColumn(ed.taskId, stItem.modelData[0])
                                    if (err.length) ed.ui.toast(err)
                                }
                            }
                        }
                    }
                }
            }

            // due / reminder / priority / list
            Flow {
                width: parent.width
                spacing: 8
                Chip {
                    id: dueChip
                    objectName: "editorDue"
                    iconName: "calendar"
                    label: ed.info.dueLabel ? ed.info.dueLabel : "Add due date"
                    set: !!ed.info.dueLabel
                    tint: ed.info.dueState === "overdue" ? theme.danger
                        : ed.info.dueState === "today" ? theme.accent : theme.fg
                    clearable: true
                    onClicked: datePop.openFor(dueChip, ed.info.dueDate, ed.info.dueTime)
                    onCleared: backend.setDue(ed.taskId, "", "")
                }
                Chip {
                    objectName: "editorRemind"
                    visible: !!ed.info.dueTime && !!ed.info.dueDate
                    iconName: "bell"
                    label: ed.info.remind ? "Reminder on" : "Reminder off"
                    set: !!ed.info.remind
                    tint: theme.accent
                    onClicked: backend.setRemind(ed.taskId, !ed.info.remind)
                }
                Chip {
                    id: prioChip
                    objectName: "editorPriority"
                    iconName: "flag"
                    label: ed.info.priority ? (ed.info.priority.charAt(0).toUpperCase() + ed.info.priority.slice(1)) : "Priority"
                    set: !!ed.info.priority
                    tint: ed.ui.priorityColor(ed.info.priority || "")
                    onClicked: { prioMenu.items = ed.ui.priorityItems(ed.info.priority || ""); prioMenu.openAt(prioChip, 0, prioChip.height + 4) }
                }
                Chip {
                    id: listChip
                    objectName: "editorList"
                    visible: !ed.info.isSubtask
                    iconName: "list"
                    label: ed.info.listName || ""
                    onClicked: { listMenu.items = ed.ui.listItems(ed.info.listId); listMenu.openAt(listChip, 0, listChip.height + 4) }
                }
            }

            // subtasks
            Column {
                visible: !ed.info.isSubtask
                width: parent.width
                spacing: 4
                Text {
                    text: "SUBTASKS" + (ed.info.subtasks && ed.info.subtasks.length
                          ? "  " + ed.info.subtasks.filter(function (s) { return s.done }).length + "/" + ed.info.subtasks.length : "")
                    color: theme.fg_faint
                    font.pixelSize: 11
                    font.bold: true
                    font.letterSpacing: 1
                }
                Repeater {
                    model: ed.info.subtasks || []
                    delegate: Rectangle {
                        id: sub
                        required property var modelData
                        width: body.width; height: 34; radius: 8
                        color: sh.hovered ? theme.hover : "transparent"
                        Rectangle {
                            id: sbox
                            width: 17; height: 17; radius: 9
                            anchors { left: parent.left; leftMargin: 6; verticalCenter: parent.verticalCenter }
                            color: sub.modelData.done ? theme.accent : "transparent"
                            border.width: sub.modelData.done ? 0 : 2
                            border.color: theme.fg_faint
                            Icon { anchors.centerIn: parent; name: "check"; size: 12; weight: 2.8; color: theme.editor; visible: sub.modelData.done }
                            HoverHandler { cursorShape: Qt.PointingHandCursor }
                            TapHandler { gesturePolicy: TapHandler.ReleaseWithinBounds; onTapped: backend.toggleDone(sub.modelData.id) }
                        }
                        Text {
                            anchors { left: sbox.right; leftMargin: 10; right: sdel.left; rightMargin: 4; verticalCenter: parent.verticalCenter }
                            text: sub.modelData.text
                            elide: Text.ElideRight
                            color: sub.modelData.done ? theme.fg_faint : theme.fg
                            font.strikeout: sub.modelData.done
                            font.pixelSize: 13
                        }
                        IconButton {
                            id: sdel
                            anchors { right: parent.right; rightMargin: 2; verticalCenter: parent.verticalCenter }
                            implicitWidth: 26; implicitHeight: 26; iconName: "x"; iconSize: 12; danger: true
                            opacity: sh.hovered ? 1 : 0
                            onClicked: backend.deleteTask(sub.modelData.id)
                        }
                        HoverHandler { id: sh }
                        TapHandler { onDoubleTapped: ed.ui.openTask(sub.modelData.id, false) }
                    }
                }
                Rectangle {
                    width: parent.width; height: 34; radius: 8
                    color: theme.input
                    border.color: subField.activeFocus ? theme.accent : theme.border
                    Icon { id: subPlus; anchors { left: parent.left; leftMargin: 8; verticalCenter: parent.verticalCenter } name: "plus"; size: 14 }
                    TextField {
                        id: subField
                        objectName: "subtaskField"
                        anchors { left: subPlus.right; leftMargin: 4; right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter }
                        placeholderText: "Add a subtask"
                        placeholderTextColor: theme.fg_faint
                        color: theme.fg
                        font.pixelSize: 13
                        selectByMouse: true
                        background: null
                        Keys.onReturnPressed: {
                            if (!text.trim().length) return
                            var err = backend.addSubtask(ed.taskId, text)
                            if (err.length) ed.ui.toast(err); else text = ""
                        }
                        Keys.onEscapePressed: { text = ""; focus = false }
                    }
                }
            }

            // back to the parent of a subtask
            Chip {
                visible: !!ed.info.isSubtask
                iconName: "left"
                label: "Back to the main task"
                onClicked: ed.ui.openTask(ed.info.parentId, false)
            }

            // notes
            Column {
                width: parent.width
                spacing: 6
                Text { text: "NOTES"; color: theme.fg_faint; font.pixelSize: 11; font.bold: true; font.letterSpacing: 1 }
                TextArea {
                    id: notesField
                    objectName: "notesField"
                    width: parent.width
                    height: Math.max(110, implicitHeight)
                    wrapMode: TextEdit.Wrap
                    placeholderText: "Add notes, links, details\u2026"
                    placeholderTextColor: theme.fg_faint
                    color: theme.fg
                    font.pixelSize: 13
                    selectByMouse: true
                    padding: 10
                    background: Rectangle {
                        radius: 8; color: theme.input
                        border.color: notesField.activeFocus ? theme.accent : theme.border
                    }
                    onTextChanged: if (activeFocus) notesSave.restart()
                    onActiveFocusChanged: if (!activeFocus) ed.commitNotes()
                }
            }
        }
    }

    // footer
    Item {
        id: foot
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: 1 }
        height: 40
        Rectangle { anchors { left: parent.left; right: parent.right; top: parent.top } height: 1; color: theme.border_soft }
        Text {
            anchors { left: parent.left; leftMargin: 18; verticalCenter: parent.verticalCenter }
            text: ed.info.created ? "Created " + ed.info.created : ""
            color: theme.fg_faint
            font.pixelSize: 12
        }
    }

    DatePopup {
        id: datePop
        parent: ed.ui ? ed.ui.overlayHost : ed
        onPicked: (d, t) => backend.setDue(ed.taskId, d, t)
    }
    PopupMenu {
        id: prioMenu
        parent: ed.ui ? ed.ui.overlayHost : ed
        onPicked: (id) => backend.setPriority(ed.taskId, id === "none" ? "" : id)
    }
    PopupMenu {
        id: listMenu
        parent: ed.ui ? ed.ui.overlayHost : ed
        onPicked: (id) => backend.moveToList(ed.taskId, id)
    }
}
