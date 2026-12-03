import QtQuick
import QtQuick.Controls.Basic

// One row of the task list: a section header, or a task / subtask with its
// checkbox, title, meta chips (due, reminder, list, subtasks, notes), hover
// actions and drag-to-reorder. `ui` is the window (openTask, priorityColor,
// deleteWithUndo, selectedTask).
Item {
    id: row
    required property int index
    required property string kind
    required property string key
    required property int taskId
    required property string text
    required property bool done
    required property int depth
    required property string priority
    required property string dueLabel
    required property string dueState
    required property string listName
    required property bool hasNotes
    required property string notes
    required property int subCount
    required property int subDone
    required property bool expanded
    required property bool remind
    required property int headerCount
    required property bool canDrag
    required property int sibIndex
    required property int sibCount
    required property string column
    property var ui
    property real rowHeight: kind === "header" ? 38 : (hasMeta ? 56 : 44) - (depth ? 4 : 0)

    readonly property bool isTask: kind === "task"
    readonly property bool hasMeta: isTask && (dueLabel.length > 0 || listName.length > 0
                                               || subCount > 0 || hasNotes || remind
                                               || (column === "doing" && depth === 0))
    readonly property bool selected: isTask && ui && ui.selectedTask === taskId
    readonly property color prioColor: ui ? ui.priorityColor(priority) : theme.fg_dim
    readonly property color dueColor: dueState === "overdue" ? theme.danger
                                    : dueState === "today" ? theme.accent
                                    : dueState === "soon" ? theme.warn : theme.fg_dim

    width: ListView.view ? ListView.view.width : 400
    height: rowHeight
    z: drag.active ? 10 : 0

    function alpha(c, a) { var k = Qt.lighter(c, 1.0); return Qt.rgba(k.r, k.g, k.b, a) }

    // ---- section header ------------------------------------------------------
    Item {
        visible: row.kind === "header"
        anchors.fill: parent
        Text {
            id: hText
            anchors { left: parent.left; leftMargin: 24; bottom: parent.bottom; bottomMargin: 8 }
            text: row.text
            color: row.text === "Overdue" ? theme.danger : theme.fg_dim
            font.pixelSize: 12
            font.bold: true
            font.letterSpacing: 0.4
        }
        Text {
            anchors { left: hText.right; leftMargin: 8; baseline: hText.baseline }
            text: row.headerCount
            color: theme.fg_faint
            font.pixelSize: 12
            font.bold: true
        }
    }

    // ---- task ------------------------------------------------------------------
    Rectangle {
        id: card
        visible: row.isTask
        x: 12 + row.depth * 34
        width: parent.width - x - 12
        height: parent.height - 4
        y: 2
        radius: 10
        color: row.selected ? theme.hover
             : hov.hovered || drag.active ? row.alpha(theme.hover, 0.55) : "transparent"
        border.width: drag.active ? 1 : 0
        border.color: theme.border
        Behavior on color { ColorAnimation { duration: 120 } }
        transform: Translate { y: drag.active ? drag.translation.y : 0 }

        // drag grip (only where manual order applies)
        Item {
            id: grip
            visible: row.canDrag
            width: 16
            anchors { left: parent.left; top: parent.top; bottom: parent.bottom }
            Icon {
                anchors.centerIn: parent
                name: "grip"; size: 14
                color: theme.fg_faint
                opacity: hov.hovered || drag.active ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 120 } }
            }
            HoverHandler { cursorShape: drag.active ? Qt.ClosedHandCursor : Qt.OpenHandCursor }
            DragHandler {
                id: drag
                objectName: "dragHandler"
                target: null
                xAxis.enabled: false
                onActiveChanged: {
                    if (!active) {
                        var step = Math.round(translation.y / row.rowHeight)
                        var to = Math.max(0, Math.min(row.sibCount - 1, row.sibIndex + step))
                        if (to !== row.sibIndex) backend.moveTask(row.taskId, to)
                    }
                }
            }
        }

        // checkbox
        Rectangle {
            id: box
            objectName: "checkbox"
            width: row.depth ? 18 : 20; height: width; radius: width / 2
            anchors { left: parent.left; leftMargin: 18; top: parent.top; topMargin: (row.depth ? 40 : 44) / 2 - height / 2 - 2 }
            color: row.done ? theme.accent : boxHov.hovered ? row.alpha(row.prioColor, 0.16) : "transparent"
            border.width: row.done ? 0 : 2
            border.color: row.priority.length ? row.prioColor : (boxHov.hovered ? theme.fg_dim : theme.fg_faint)
            scale: boxTap.pressed ? 0.85 : 1
            Behavior on color { ColorAnimation { duration: 160 } }
            Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutBack } }
            Icon {
                anchors.centerIn: parent
                name: "check"; size: parent.width - 6; weight: 2.8
                color: row.done ? theme.editor : row.prioColor
                opacity: row.done ? 1 : boxHov.hovered ? 0.7 : 0
                scale: row.done ? 1 : 0.7
                Behavior on opacity { NumberAnimation { duration: 140 } }
                Behavior on scale { NumberAnimation { duration: 200; easing.type: Easing.OutBack } }
            }
            HoverHandler { id: boxHov; cursorShape: Qt.PointingHandCursor }
            TapHandler { id: boxTap; gesturePolicy: TapHandler.ReleaseWithinBounds; onTapped: backend.toggleDone(row.taskId) }
        }

        // title + meta
        Column {
            id: textCol
            anchors { left: box.right; leftMargin: 12; right: actions.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
            spacing: 4
            Text {
                id: title
                width: parent.width
                text: row.text
                elide: Text.ElideRight
                color: row.done ? theme.fg_faint : theme.fg
                font.pixelSize: row.depth ? 13 : 14
                font.bold: !row.done && row.depth === 0
                font.strikeout: row.done
                Behavior on color { ColorAnimation { duration: 180 } }
            }
            Row {
                visible: row.hasMeta
                spacing: 12
                Meta {
                    objectName: "inProgressTag"
                    visible: row.column === "doing" && row.depth === 0
                    iconName: "progress"
                    label: "In progress"
                    tint: theme.warn
                }
                Meta {
                    visible: row.dueLabel.length > 0
                    iconName: row.dueState === "text" ? "note" : "calendar"
                    label: row.dueLabel
                    tint: row.dueColor
                }
                Meta { visible: row.remind && !row.done; iconName: "bell"; label: ""; tint: row.dueColor }
                Meta { visible: row.listName.length > 0; iconName: "list"; label: row.listName }
                Meta {
                    objectName: "subtaskToggle"
                    visible: row.subCount > 0
                    iconName: row.expanded ? "chevron" : "chevron_right"
                    label: row.subDone + "/" + row.subCount
                    tint: row.subDone === row.subCount ? theme.success : theme.fg_dim
                    clickable: true
                    onClicked: backend.toggleExpanded(row.taskId)
                }
                Meta { visible: row.hasNotes; iconName: "note"; label: "" }
            }
        }

        // hover actions
        Row {
            id: actions
            anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter }
            spacing: 2
            opacity: hov.hovered || row.selected ? 1 : 0
            visible: opacity > 0.01
            Behavior on opacity { NumberAnimation { duration: 120 } }
            Rectangle {
                visible: row.priority.length > 0 && !row.done
                width: 8; height: 8; radius: 4
                color: row.prioColor
                anchors.verticalCenter: parent.verticalCenter
            }
            Item { width: 4; height: 1 }
            IconButton {
                visible: row.depth === 0 && !row.done
                objectName: "addSubtaskButton"
                iconName: "subtask"; tip: "Add a subtask"
                onClicked: row.ui.openTask(row.taskId, true)
            }
            IconButton {
                objectName: "deleteButton"
                iconName: "trash"; danger: true; tip: "Delete"
                onClicked: row.ui.deleteWithUndo(row.taskId, row.text)
            }
        }

        HoverHandler { id: hov }
        TapHandler {
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            onTapped: (point, button) => {
                if (button === Qt.RightButton) row.ui.openRowMenu(row.taskId, card, point.position.x, point.position.y)
                else row.ui.openTask(row.taskId, false)
            }
        }
    }

    // priority accent when not hovered: a thin bar on the card's left edge
    Rectangle {
        visible: row.isTask && row.priority.length > 0 && !row.done
        x: card.x + 3; y: card.y + 12
        width: 3; height: card.height - 24; radius: 2
        color: row.prioColor
        opacity: hov.hovered ? 0 : 0.8
        Behavior on opacity { NumberAnimation { duration: 120 } }
        transform: Translate { y: drag.active ? drag.translation.y : 0 }
    }

    component Meta: Row {
        id: meta
        property string iconName
        property string label
        property color tint: theme.fg_dim
        property bool clickable: false
        signal clicked()
        spacing: 4
        Icon { name: meta.iconName; size: 13; color: meta.tint; anchors.verticalCenter: parent.verticalCenter }
        Text {
            visible: meta.label.length > 0
            text: meta.label
            color: meta.tint
            font.pixelSize: 12
            font.bold: true
            anchors.verticalCenter: parent.verticalCenter
        }
        HoverHandler { enabled: meta.clickable; cursorShape: Qt.PointingHandCursor }
        TapHandler { enabled: meta.clickable; gesturePolicy: TapHandler.ReleaseWithinBounds; onTapped: meta.clicked() }
    }
}
