import QtQuick

// The gap between two cards doubles as a drag handle. A short rounded
// grip appears on hover. vertical = a vertical bar (drags in x).
Item {
    id: sp
    property bool vertical: true
    signal moved(real delta)
    implicitWidth: vertical ? 8 : 0
    implicitHeight: vertical ? 0 : 8
    Rectangle {
        anchors.centerIn: parent
        width: sp.vertical ? 3 : 36
        height: sp.vertical ? 36 : 3
        radius: 1.5
        color: drag.active ? ide.colors.accent : ide.colors.border
        opacity: drag.active || hov.hovered ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 120 } }
    }
    HoverHandler { id: hov; cursorShape: sp.vertical ? Qt.SizeHorCursor : Qt.SizeVerCursor }
    DragHandler {
        id: drag
        target: null
        xAxis.enabled: sp.vertical
        yAxis.enabled: !sp.vertical
        property real last: 0
        onActiveChanged: last = 0
        onTranslationChanged: {
            const v = sp.vertical ? translation.x : translation.y
            sp.moved(v - last)
            last = v
        }
    }
}
