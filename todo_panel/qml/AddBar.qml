import QtQuick
import QtQuick.Controls.Basic

// Quick add: type a task, optionally pick a due date, priority and list
// with the chips, press Enter. "!high" and "#work" in the text work too.
Rectangle {
    id: bar
    property var ui
    property string dueDate: ""
    property string dueTime: ""
    property string priority: ""
    property string listId: ""
    objectName: "addBar"

    function focusInput() { input.forceActiveFocus() }
    function submit() {
        if (!input.text.trim().length) return
        var err = backend.addTask(input.text, dueDate, dueTime, priority, listId)
        if (err.length) { ui.toast(err); return }
        input.text = ""
        dueDate = ""; dueTime = ""; priority = ""
    }

    height: 48
    radius: 12
    color: theme.input
    border.color: input.activeFocus ? theme.accent : theme.border
    Behavior on border.color { ColorAnimation { duration: 150 } }

    Rectangle {
        id: plus
        anchors { left: parent.left; leftMargin: 12; verticalCenter: parent.verticalCenter }
        width: 24; height: 24; radius: 12
        color: input.activeFocus || input.text.length ? theme.accent : "transparent"
        border.width: input.activeFocus || input.text.length ? 0 : 2
        border.color: theme.fg_faint
        Behavior on color { ColorAnimation { duration: 150 } }
        Icon {
            anchors.centerIn: parent
            name: "plus"; size: 14; weight: 2.6
            color: input.activeFocus || input.text.length ? theme.editor : theme.fg_dim
        }
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        TapHandler { gesturePolicy: TapHandler.ReleaseWithinBounds; onTapped: input.text.length ? bar.submit() : bar.focusInput() }
    }

    TextField {
        id: input
        objectName: "addInput"
        anchors { left: plus.right; leftMargin: 8; right: chips.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
        placeholderText: backend.view === "today" ? "Add a task for today" : "Add a task \u2014 try \u201cPay rent !high #work\u201d"
        placeholderTextColor: theme.fg_faint
        color: theme.fg
        font.pixelSize: 14
        selectByMouse: true
        background: null
        Keys.onReturnPressed: bar.submit()
        Keys.onEnterPressed: bar.submit()
        Keys.onEscapePressed: { text = ""; focus = false }
    }

    Row {
        id: chips
        anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter }
        spacing: 6
        Chip {
            id: dueChip
            objectName: "addDue"
            iconName: "calendar"
            label: bar.dueDate.length ? backend.dueLabel(bar.dueDate, bar.dueTime) : ""
            set: bar.dueDate.length > 0
            tint: theme.accent
            clearable: true
            onClicked: datePop.openFor(dueChip, bar.dueDate, bar.dueTime)
            onCleared: { bar.dueDate = ""; bar.dueTime = "" }
        }
        Chip {
            id: prioChip
            objectName: "addPriority"
            iconName: "flag"
            label: bar.priority.length ? bar.priority.charAt(0).toUpperCase() + bar.priority.slice(1) : ""
            set: bar.priority.length > 0
            tint: bar.ui.priorityColor(bar.priority)
            onClicked: { prioMenu.items = bar.ui.priorityItems(bar.priority); prioMenu.openAt(prioChip, 0, prioChip.height + 4) }
        }
        Chip {
            id: listChip
            objectName: "addList"
            visible: !backend.isListView
            iconName: "list"
            label: bar.listId.length ? bar.ui.listName(bar.listId) : ""
            set: bar.listId.length > 0
            tint: theme.accent
            onClicked: { listMenu.items = bar.ui.listItems(bar.listId); listMenu.openAt(listChip, 0, listChip.height + 4) }
        }
    }

    DatePopup {
        id: datePop
        parent: bar.ui ? bar.ui.overlayHost : bar
        onPicked: (d, t) => { bar.dueDate = d; bar.dueTime = t; input.forceActiveFocus() }
    }
    PopupMenu {
        id: prioMenu
        parent: bar.ui ? bar.ui.overlayHost : bar
        onPicked: (id) => { bar.priority = id === "none" ? "" : id; input.forceActiveFocus() }
    }
    PopupMenu {
        id: listMenu
        parent: bar.ui ? bar.ui.overlayHost : bar
        onPicked: (id) => { bar.listId = id; input.forceActiveFocus() }
    }
}
