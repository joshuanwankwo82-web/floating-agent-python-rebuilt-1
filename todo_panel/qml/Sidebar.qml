import QtQuick
import QtQuick.Controls.Basic

// Left column: search, the four smart views and the named lists.
Rectangle {
    id: side
    property var confirm
    property var menuHost
    objectName: "sidebar"
    color: theme.panel

    function focusSearch() { search.forceActiveFocus(); search.selectAll() }
    function alpha(c, a) { var k = Qt.lighter(c, 1.0); return Qt.rgba(k.r, k.g, k.b, a) }

    Rectangle { anchors { right: parent.right; top: parent.top; bottom: parent.bottom } width: 1; color: theme.border_soft }

    Flickable {
        id: flick
        anchors { fill: parent; rightMargin: 1 }
        contentHeight: col.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: flick.contentHeight > flick.height ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff }

        Column {
            id: col
            x: 12; y: 12
            width: side.width - 25
            spacing: 2

            // search
            Rectangle {
                width: parent.width; height: 34; radius: 9
                color: theme.input
                border.color: search.activeFocus ? theme.accent : theme.border
                Behavior on border.color { ColorAnimation { duration: 140 } }
                Icon { id: sIcon; anchors { left: parent.left; leftMargin: 10; verticalCenter: parent.verticalCenter } name: "search"; size: 15 }
                TextField {
                    id: search
                    objectName: "searchField"
                    anchors { left: sIcon.right; leftMargin: 4; right: clearSearch.left; verticalCenter: parent.verticalCenter }
                    placeholderText: "Search tasks"
                    placeholderTextColor: theme.fg_faint
                    color: theme.fg
                    font.pixelSize: 13
                    selectByMouse: true
                    background: null
                    text: backend.search
                    onTextEdited: backend.setSearch(text)
                    Keys.onEscapePressed: { text = ""; backend.setSearch("") }
                }
                IconButton {
                    id: clearSearch
                    visible: search.text.length > 0
                    anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter }
                    implicitWidth: 24; implicitHeight: 24; iconName: "x"; iconSize: 12
                    onClicked: { search.text = ""; backend.setSearch("") }
                }
            }
            Item { width: 1; height: 10 }

            Repeater {
                model: [
                    { id: "today", label: "Today", icon: "sun" },
                    { id: "planned", label: "Planned", icon: "calendar" },
                    { id: "all", label: "All tasks", icon: "inbox" },
                    { id: "completed", label: "Completed", icon: "done_all" }
                ]
                delegate: NavRow {
                    required property var modelData
                    objectName: "nav_" + modelData.id
                    viewId: modelData.id
                    label: modelData.label
                    iconName: modelData.icon
                    count: backend.counts[modelData.id] || 0
                    alert: modelData.id === "today" && (backend.counts.overdue || 0) > 0
                }
            }

            Item { width: 1; height: 14 }
            Item {
                width: parent.width; height: 26
                Text {
                    anchors { left: parent.left; leftMargin: 10; verticalCenter: parent.verticalCenter }
                    text: "LISTS"
                    color: theme.fg_faint
                    font.pixelSize: 11
                    font.bold: true
                    font.letterSpacing: 1
                }
                IconButton {
                    objectName: "addListButton"
                    anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                    implicitWidth: 24; implicitHeight: 24; iconName: "plus"; iconSize: 14
                    tip: "New list"
                    onClicked: side.confirm.prompt("New list", "", "", "Create",
                                                   function (name) { return backend.addList(name) })
                }
            }
            Repeater {
                model: backend.lists
                delegate: NavRow {
                    required property var modelData
                    objectName: "list_" + modelData.id
                    viewId: "list:" + modelData.id
                    label: modelData.name
                    iconName: "list"
                    count: modelData.count
                    listId: modelData.id
                }
            }
        }
    }

    PopupMenu {
        id: listMenu
        parent: side.menuHost
        property string listId: ""
        property string listName: ""
        items: [
            { id: "rename", label: "Rename list", icon: "pen" },
            { id: "delete", label: "Delete list", icon: "trash", danger: true }
        ]
        onPicked: (id) => {
            var lid = listMenu.listId, lname = listMenu.listName
            if (id === "rename") {
                side.confirm.prompt("Rename list", "", lname, "Rename",
                                    function (name) { return backend.renameList(lid, name) })
            } else if (id === "delete") {
                var n = backend.listTaskCount(lid)
                side.confirm.ask("Delete \u201c" + lname + "\u201d?",
                                 n ? ("Its " + n + " task" + (n === 1 ? "" : "s") + " will be deleted too.")
                                   : "The list is empty.",
                                 "Delete", true,
                                 function () {
                                     var err = backend.deleteList(lid)
                                     if (err.length) side.confirm.ask("Can't delete it", err, "OK", false, null)
                                 })
            }
        }
    }

    component NavRow: Rectangle {
        id: nav
        property string viewId
        property string label
        property string iconName
        property int count: 0
        property bool alert: false
        property string listId: ""
        readonly property bool selected: backend.view === viewId
        width: col.width; height: 36; radius: 9
        color: selected ? theme.hover : nh.hovered ? side.alpha(theme.hover, 0.6) : "transparent"
        Behavior on color { ColorAnimation { duration: 130 } }

        Rectangle {
            anchors { left: parent.left; verticalCenter: parent.verticalCenter }
            width: 3; height: nav.selected ? 18 : 0; radius: 2
            color: theme.accent
            Behavior on height { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
        }
        Icon {
            id: navIcon
            anchors { left: parent.left; leftMargin: 12; verticalCenter: parent.verticalCenter }
            name: nav.iconName; size: 17
            color: nav.selected ? theme.fg_bright : theme.fg_dim
        }
        Text {
            anchors { left: navIcon.right; leftMargin: 11; right: badge.left; rightMargin: 6; verticalCenter: parent.verticalCenter }
            text: nav.label
            elide: Text.ElideRight
            color: nav.selected ? theme.fg_bright : theme.fg
            font.pixelSize: 13
            font.bold: true
        }
        Rectangle {
            id: badge
            anchors { right: more.visible ? more.left : parent.right; rightMargin: more.visible ? 2 : 10; verticalCenter: parent.verticalCenter }
            visible: nav.count > 0
            width: Math.max(20, cnt.implicitWidth + 10); height: 20; radius: 10
            color: nav.alert ? side.alpha(theme.danger, 0.18) : "transparent"
            Text {
                id: cnt
                anchors.centerIn: parent
                text: nav.count
                color: nav.alert ? theme.danger : theme.fg_faint
                font.pixelSize: 12
                font.bold: true
            }
        }
        IconButton {
            id: more
            visible: nav.listId.length > 0 && (nh.hovered || listMenu.opened && listMenu.listId === nav.listId)
            anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter }
            implicitWidth: 24; implicitHeight: 24; iconName: "more"; iconSize: 14
            onClicked: {
                listMenu.listId = nav.listId; listMenu.listName = nav.label
                listMenu.openAt(more, 0, more.height + 4)
            }
        }
        HoverHandler { id: nh; cursorShape: Qt.PointingHandCursor }
        TapHandler {
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            onTapped: (point, button) => {
                if (button === Qt.RightButton && nav.listId.length) {
                    listMenu.listId = nav.listId; listMenu.listName = nav.label
                    listMenu.openAt(nav, point.position.x, point.position.y)
                } else {
                    backend.setView(nav.viewId)
                }
            }
            onDoubleTapped: if (nav.listId.length) {
                var lid = nav.listId
                side.confirm.prompt("Rename list", "", nav.label, "Rename",
                                    function (name) { return backend.renameList(lid, name) })
            }
        }
    }
}
