import QtQuick
import QtQuick.Controls.Basic

// One kanban column: header (colour dot, title, count, + / clear), an inline
// "add here" field, the cards, and the drop line while a card is dragged over.
Rectangle {
    id: col
    property string columnId: "todo"
    property string title: ""
    property var board
    property var ui
    property bool adding: false
    readonly property var model: backend.columnModel(columnId)
    readonly property int count: backend.columnCounts[columnId] || 0
    readonly property color tint: columnId === "doing" ? theme.warn
                                : columnId === "done" ? theme.success : theme.fg_dim
    readonly property color lineColor: columnId === "todo" ? theme.accent : tint
    readonly property bool dropTarget: !!board && board.dragId >= 0 && board.hoverColumn === columnId
    readonly property bool canAdd: columnId !== "done" && backend.view !== "completed"

    objectName: "column_" + columnId
    radius: 12
    color: dropTarget ? alpha(tint, 0.10) : alpha(theme.panel, 0.85)
    border.width: 1
    border.color: dropTarget ? alpha(tint, 0.7) : theme.border_soft
    Behavior on color { ColorAnimation { duration: 140 } }
    Behavior on border.color { ColorAnimation { duration: 140 } }

    function alpha(c, a) { var k = Qt.lighter(c, 1.0); return Qt.rgba(k.r, k.g, k.b, a) }

    // where a card dropped at scene point (sx, sy) would go: 0..count
    function insertIndexAt(sx, sy) {
        var p = cards.mapFromItem(null, sx, sy)
        var cy = p.y + cards.contentY
        for (var i = 0; i < cards.count; i++) {
            var it = cards.itemAtIndex(i)
            if (it && it.y + it.height / 2 > cy) return i
        }
        return cards.count
    }
    function indicatorY(idx) {
        if (cards.count === 0) return cards.y + 2
        var last = idx >= cards.count
        var it = cards.itemAtIndex(last ? cards.count - 1 : idx)
        if (!it) return cards.y + 2
        var y = cards.contentItem.mapToItem(col, 0, last ? it.y + it.height : it.y).y
        return Math.max(cards.y - 2, Math.min(cards.y + cards.height, y + (last ? 3 : -5)))
    }
    function autoScroll(sx, sy) {
        var p = cards.mapFromItem(null, sx, sy)
        if (p.x < 0 || p.x > cards.width || cards.contentHeight <= cards.height) return false
        var edge = 40
        if (p.y < edge && p.y > -30) {
            var top = cards.originY
            if (cards.contentY <= top) return false
            cards.contentY = Math.max(top, cards.contentY - 10)
            return true
        }
        if (p.y > cards.height - edge && p.y < cards.height + 30) {
            var maxY = cards.originY + cards.contentHeight - cards.height + cards.bottomMargin
            if (cards.contentY >= maxY) return false
            cards.contentY = Math.min(maxY, cards.contentY + 10)
            return true
        }
        return false
    }
    function reveal(taskId) {
        var r = model ? model.rowOfTask(taskId) : -1
        if (r >= 0) cards.positionViewAtIndex(r, ListView.Contain)
        return r >= 0
    }
    function startAdd() {
        adding = true
        Qt.callLater(function () { addField.forceActiveFocus() })
    }

    // ---- header ------------------------------------------------------------
    Item {
        id: head
        anchors { left: parent.left; right: parent.right; top: parent.top }
        height: 46
        Rectangle {
            id: dot
            width: 10; height: 10; radius: 5
            color: col.tint
            anchors { left: parent.left; leftMargin: 14; verticalCenter: parent.verticalCenter }
        }
        Text {
            id: ttl
            objectName: "columnTitle"
            text: col.title
            color: theme.fg_bright
            font.pixelSize: 13
            font.bold: true
            anchors { left: dot.right; leftMargin: 8; verticalCenter: parent.verticalCenter }
        }
        Rectangle {
            objectName: "columnCount"
            anchors { left: ttl.right; leftMargin: 8; verticalCenter: parent.verticalCenter }
            height: 20; width: Math.max(22, cnt.implicitWidth + 12); radius: 10
            color: col.alpha(col.tint, 0.16)
            Text {
                id: cnt
                anchors.centerIn: parent
                text: col.count
                color: col.tint
                font.pixelSize: 11
                font.bold: true
            }
        }
        Row {
            anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter }
            spacing: 2
            IconButton {
                objectName: "columnClear"
                visible: col.columnId === "done" && col.count > 0
                iconName: "sweep"
                tip: "Clear these done tasks"
                onClicked: {
                    var n = col.count
                    col.ui.askConfirm("Clear done tasks?",
                                      n + " done task" + (n === 1 ? "" : "s") + " in this column will be deleted.",
                                      "Clear", true, function () { backend.clearDoneColumn() })
                }
            }
            IconButton {
                objectName: "columnAdd"
                visible: col.canAdd
                iconName: col.adding ? "x" : "plus"
                tip: col.adding ? "Close" : "Add to " + col.title
                onClicked: col.adding ? (col.adding = false) : col.startAdd()
            }
        }
    }

    // ---- inline add ----------------------------------------------------------
    Rectangle {
        id: addBox
        anchors { left: parent.left; right: parent.right; top: head.bottom; leftMargin: 8; rightMargin: 8 }
        height: col.adding ? 40 : 0
        visible: height > 1
        clip: true
        radius: 10
        color: theme.input
        border.color: addField.activeFocus ? theme.accent : theme.border
        Behavior on height { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
        TextField {
            id: addField
            objectName: "columnAddField"
            anchors.fill: parent
            anchors.margins: 2
            leftPadding: 10
            placeholderText: col.columnId === "doing" ? "Something you're on now\u2026" : "Add a task\u2026"
            color: theme.fg
            placeholderTextColor: theme.fg_faint
            font.pixelSize: 13
            background: null
            function commit() {
                var t = text.trim()
                if (!t.length) return
                var err = backend.addToColumn(t, col.columnId)
                if (err.length) col.ui.toast(err)
                else text = ""
            }
            Keys.onReturnPressed: (e) => { e.accepted = true; commit() }
            Keys.onEnterPressed: (e) => { e.accepted = true; commit() }
            Keys.onEscapePressed: { text = ""; col.adding = false }
            onActiveFocusChanged: if (!activeFocus && !text.length) col.adding = false
        }
    }

    // ---- cards ---------------------------------------------------------------
    ListView {
        id: cards
        objectName: "cards_" + col.columnId
        anchors {
            left: parent.left; right: parent.right; top: addBox.bottom; bottom: parent.bottom
            leftMargin: 8; rightMargin: 8; topMargin: col.adding ? 8 : 0; bottomMargin: 2
        }
        clip: true
        spacing: 8
        model: col.model
        boundsBehavior: Flickable.StopAtBounds
        bottomMargin: 10
        cacheBuffer: 2000
        reuseItems: false
        ScrollBar.vertical: ScrollBar { policy: cards.contentHeight > cards.height ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff }
        delegate: BoardCard { ui: col.ui; board: col.board }

        // cards fade themselves in (BoardCard); only the reshuffle animates here
    }

    // empty column
    Rectangle {
        objectName: "columnEmpty"
        visible: cards.count === 0 && !col.adding
        anchors { left: parent.left; right: parent.right; top: head.bottom; leftMargin: 8; rightMargin: 8 }
        height: 92
        radius: 10
        color: "transparent"
        border.width: 1
        border.color: col.dropTarget ? col.alpha(col.tint, 0.8) : theme.border_soft
        Column {
            anchors.centerIn: parent
            width: parent.width - 24
            spacing: 6
            Icon {
                anchors.horizontalCenter: parent.horizontalCenter
                name: col.columnId === "doing" ? "progress" : col.columnId === "done" ? "done_all" : "inbox"
                size: 20
                color: col.dropTarget ? col.tint : theme.fg_faint
            }
            Text {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
                text: col.dropTarget ? "Drop here"
                    : backend.search.length ? "No matches"
                    : col.columnId === "todo" ? "Nothing to do"
                    : col.columnId === "doing" ? "Drag a task here when you start it"
                    : "Finished tasks land here"
                color: col.dropTarget ? col.tint : theme.fg_dim
                font.pixelSize: 12
                font.bold: true
            }
        }
    }

    // where the dragged card will land
    Rectangle {
        objectName: "dropIndicator"
        visible: col.dropTarget && col.board.hoverIndex >= 0 && cards.count > 0 && !backend.boardSorted
        z: 5
        x: 12
        width: col.width - 24
        height: 3
        radius: 2
        color: col.lineColor
        y: col.dropTarget ? col.indicatorY(col.board.hoverIndex) + 0 * cards.contentY : 0
        Rectangle { width: 9; height: 9; radius: 5; color: parent.color; anchors.verticalCenter: parent.verticalCenter; x: -4 }
    }
}
