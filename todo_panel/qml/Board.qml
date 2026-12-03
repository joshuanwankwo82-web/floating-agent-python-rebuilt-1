import QtQuick
import QtQuick.Controls.Basic

// The kanban board: To do / In progress / Done side by side, filtered by the
// sidebar exactly like the list. Drag a card to another column (or up/down
// inside one) and it lands where the blue line shows --
// backend.moveCard(id, column, beforeId). Click a card for its details,
// right-click (or ···) for the quick menu.
//
// Dragging uses a "ghost" card drawn here on top of everything, so a card can
// leave its column's clipped list; the real card dims in place until drop.
Item {
    id: boardRoot
    objectName: "board"
    property var ui
    readonly property real pad: 16
    readonly property real gap: 12
    readonly property real colWidth: Math.max(236, (width - 2 * pad - 2 * gap) / 3)

    // ---- drag state --------------------------------------------------------
    property int dragId: -1
    property string dragFrom: ""
    property string dragText: ""
    property string dragDue: ""
    property string dragPriority: ""
    property real grabX: 0
    property real grabY: 0
    property real ghostW: 0
    property real ghostH: 0
    property point pointer: Qt.point(0, 0)     // board coordinates
    property point lastScene: Qt.point(0, 0)
    property string hoverColumn: ""
    property int hoverIndex: -1

    function columnItem(id) {
        for (var i = 0; i < cols.count; i++) {
            var c = cols.itemAt(i)
            if (c && c.columnId === id) return c
        }
        return null
    }
    function reveal(taskId) {
        for (var i = 0; i < cols.count; i++) {
            var c = cols.itemAt(i)
            if (c && c.reveal(taskId)) {
                flick.contentX = Math.max(0, Math.min(c.x + boardRoot.pad - (flick.width - c.width) / 2,
                                                      flick.contentWidth - flick.width))
                return true
            }
        }
        return false
    }

    function startDrag(card, press, now) {
        var local = card.mapFromItem(null, press.x, press.y)
        grabX = local.x
        grabY = local.y
        ghostW = card.width
        ghostH = card.height
        dragFrom = card.column
        dragText = card.text
        dragDue = card.dueLabel
        dragPriority = card.priority
        dragId = card.taskId
        updateDrag(now.x, now.y)
    }
    function updateDrag(sx, sy) {
        if (dragId < 0) return
        lastScene = Qt.point(sx, sy)
        pointer = boardRoot.mapFromItem(null, sx, sy)
        var hit = "", idx = -1
        for (var i = 0; i < cols.count; i++) {
            var c = cols.itemAt(i)
            if (!c) continue
            var p = c.mapFromItem(null, sx, sy)
            if (p.x >= 0 && p.x <= c.width && p.y >= -12 && p.y <= c.height + 12) {
                hit = c.columnId
                idx = c.insertIndexAt(sx, sy)
                break
            }
        }
        hoverColumn = hit
        hoverIndex = idx
    }
    function endDrag() {
        if (dragId < 0) return
        updateDrag(lastScene.x, lastScene.y)
        var id = dragId, col = hoverColumn, idx = hoverIndex
        cancelDrag()
        if (col.length) dropAt(id, col, idx)
    }
    function cancelDrag() {
        dragId = -1
        hoverColumn = ""
        hoverIndex = -1
    }
    // Put task `id` into column `columnId` at visual position `index`
    // (0 = top; past the end = bottom). Also what the tests drive.
    function dropAt(id, columnId, index) {
        var c = columnItem(columnId)
        if (!c) return ""
        var m = c.model
        if (backend.boardSorted) {
            // due-time order: only the column can change
            if (m.rowOfTask(id) >= 0) return ""
            var e = backend.setColumn(id, columnId)
            if (e.length) ui.toast(e)
            return e
        }
        var before = -1
        var n = m.rowCount()
        for (var i = Math.max(0, index); i < n; i++) {
            var r = m.get(i)
            if (r.taskId !== id) { before = r.taskId; break }
        }
        var err = backend.moveCard(id, columnId, before)
        if (err.length) ui.toast(err)
        return err
    }

    Keys.onEscapePressed: cancelDrag()

    // while dragging near a list's top/bottom (or the board's sides), scroll
    Timer {
        interval: 30
        repeat: true
        running: boardRoot.dragId >= 0
        onTriggered: {
            var moved = false
            var c = boardRoot.columnItem(boardRoot.hoverColumn)
            if (c) moved = c.autoScroll(boardRoot.lastScene.x, boardRoot.lastScene.y)
            if (flick.contentWidth > flick.width) {
                if (boardRoot.pointer.x < 40) { flick.contentX = Math.max(0, flick.contentX - 14); moved = true }
                else if (boardRoot.pointer.x > boardRoot.width - 40) {
                    flick.contentX = Math.min(flick.contentWidth - flick.width, flick.contentX + 14); moved = true
                }
            }
            if (moved) boardRoot.updateDrag(boardRoot.lastScene.x, boardRoot.lastScene.y)
        }
    }

    Flickable {
        id: flick
        anchors.fill: parent
        contentWidth: columnsRow.width + 2 * boardRoot.pad
        contentHeight: height
        flickableDirection: Flickable.HorizontalFlick
        interactive: false            // cards own horizontal drags; scroll bar / wheel scroll
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.horizontal: ScrollBar {
            policy: flick.contentWidth > flick.width + 1 ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff
        }
        WheelHandler {                // sideways wheel / touchpad swipe
            orientation: Qt.Horizontal
            enabled: flick.contentWidth > flick.width + 1
            onWheel: (ev) => {
                var dx = ev.pixelDelta.x !== 0 ? ev.pixelDelta.x : ev.angleDelta.x / 2
                flick.contentX = Math.max(0, Math.min(flick.contentWidth - flick.width, flick.contentX - dx))
            }
        }

        Row {
            id: columnsRow
            x: boardRoot.pad
            y: 6
            height: flick.height - y - boardRoot.pad
            spacing: boardRoot.gap
            Repeater {
                id: cols
                model: backend.columns
                delegate: BoardColumn {
                    required property var modelData
                    columnId: modelData.id
                    title: modelData.title
                    width: boardRoot.colWidth
                    height: columnsRow.height
                    board: boardRoot
                    ui: boardRoot.ui
                }
            }
        }
    }

    // the card under the pointer while dragging
    Rectangle {
        id: ghost
        objectName: "dragGhost"
        visible: boardRoot.dragId >= 0
        z: 100
        x: boardRoot.pointer.x - boardRoot.grabX
        y: boardRoot.pointer.y - boardRoot.grabY
        width: boardRoot.ghostW
        height: boardRoot.ghostH
        radius: 10
        rotation: 2
        color: theme.editor
        border.width: 1.5
        border.color: theme.accent
        opacity: 1
        // soft drop shadow (no MultiEffect)
        Rectangle { z: -1; anchors.fill: parent; anchors.margins: -3; anchors.topMargin: 2; anchors.bottomMargin: -7; radius: 13; color: Qt.rgba(0, 0, 0, 0.22) }
        Rectangle {
            visible: boardRoot.dragPriority.length > 0
            x: 0; y: 10; width: 3; height: parent.height - 20; radius: 2
            color: boardRoot.ui ? boardRoot.ui.priorityColor(boardRoot.dragPriority) : theme.fg_dim
        }
        Column {
            anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: 39; rightMargin: 12; topMargin: 12 }
            spacing: 6
            Text {
                width: parent.width
                text: boardRoot.dragText
                wrapMode: Text.Wrap
                maximumLineCount: 3
                elide: Text.ElideRight
                color: theme.fg
                font.pixelSize: 13
                font.bold: true
            }
            Text {
                visible: boardRoot.dragDue.length > 0
                text: boardRoot.dragDue
                color: theme.fg_dim
                font.pixelSize: 11
                font.bold: true
            }
        }
    }
}
