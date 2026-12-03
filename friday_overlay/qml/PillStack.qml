// The stack of minimized-panel pills hanging under Friday's circle.
// One small frameless window that follows the circle; Python
// (friday_overlay.pills) owns the model and the window position.
import QtQuick
import QtQuick.Window

Window {
    id: stack
    flags: Qt.FramelessWindowHint | Qt.Tool
           | Qt.WindowDoesNotAcceptFocus | Qt.NoDropShadowWindowHint
    color: "transparent"
    title: "Friday pills"

    readonly property int lineLen: pills.lineLen
    readonly property color lineColor: pillTheme.line
    readonly property int pillW: pills.pillW
    readonly property int pillH: pills.pillH
    readonly property int step: pills.step
    readonly property real scaleF: pills.scaleF

    width: pillW + Math.round(14 * scaleF)
    // grow at once; shrink only after a pill has finished folding away
    readonly property int wanted: Math.max(1, pills.slotCount) * step + Math.round(6 * scaleF)
    property int shownHeight: wanted
    height: shownHeight
    onWantedChanged: {
        if (wanted >= shownHeight) { shrink.stop(); shownHeight = wanted }
        else shrink.restart()
    }
    Timer { id: shrink; interval: 320; onTriggered: stack.shownHeight = stack.wanted }

    signal pillGone(string pillId)
    onPillGone: (pillId) => pills.removed(pillId)

    Repeater {
        id: repeater
        model: pills.model
        delegate: Pill {}
    }

    // ---- the two-IDE workspace group: hover shows both workspaces ----------
    property var peekPill: null
    function pillHovered(item, inside) {
        if (inside && item.groupCount > 1) {
            peekHide.stop()
            peekPill = item
            peek.labels = pills.groupLabels(item.pillId)
            peek.colors = pills.groupColors(item.pillId)
            peek.place()
            peek.visible = true
        } else if (!inside && peek.visible) {
            peekHide.restart()
        }
    }
    Timer {
        id: peekHide
        interval: 220
        onTriggered: if (!peek.hovered) peek.visible = false
    }
    Connections {
        target: pills
        function onPeekClosed() { peekHide.stop(); peek.visible = false }
        function onGroupChanged(pillId) {
            if (peek.visible && stack.peekPill && stack.peekPill.pillId === pillId) {
                peek.labels = pills.groupLabels(pillId)
                peek.colors = pills.groupColors(pillId)
            }
        }
    }

    Window {
        id: peek
        transientParent: stack
        flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
               | Qt.WindowDoesNotAcceptFocus | Qt.NoDropShadowWindowHint
        color: "transparent"
        property var labels: []
        property var colors: []
        property bool hovered: peekHover.hovered
        readonly property real sf: stack.scaleF
        readonly property int rowH: Math.max(20, Math.round(28 * sf))
        readonly property int connector: Math.max(5, Math.round(7 * sf))
        width: Math.round(Math.max(116, Math.min(165, longest() * 7 + 42)) * sf) + connector
        height: rowH * Math.min(2, labels.length) + Math.round(6 * sf)
        function longest() {
            var n = 0
            for (var i = 0; i < Math.min(2, labels.length); ++i) n = Math.max(n, labels[i].length)
            return n
        }
        // opens toward the middle of the screen, like the pill's chevron:
        // to the left of the pill while the circle is on the right half
        readonly property bool toLeft: pills.onRight
        function place() {
            if (!stack.peekPill) return
            x = toLeft ? stack.x + (stack.width - stack.pillW) / 2 - width + 2
                       : stack.x + (stack.width + stack.pillW) / 2 - 2
            y = stack.y + stack.peekPill.y + stack.lineLen + stack.pillH / 2 - height / 2
        }
        onHoveredChanged: if (hovered) peekHide.stop(); else peekHide.restart()
        onVisibleChanged: { content.opacity = 0; content.x = toLeft ? 8 : -8; if (visible) peekIn.restart() }

        Item {
            id: content
            width: parent.width; height: parent.height
            ParallelAnimation {
                id: peekIn
                NumberAnimation { target: content; property: "opacity"; to: 1; duration: 180 }
                NumberAnimation { target: content; property: "x"; to: 0; duration: 220; easing.type: Easing.OutCubic }
            }
            HoverHandler { id: peekHover }
            Rectangle {                            // connector to the pill
                x: peek.toLeft ? parent.width - peek.connector : 0; y: parent.height / 2
                width: peek.connector; height: 1
                color: Qt.rgba(stack.lineColor.r, stack.lineColor.g, stack.lineColor.b, pillTheme.line_alpha)
            }
            Column {
                x: peek.toLeft ? 2 : peek.connector + 2; y: 3
                spacing: 0
                Repeater {
                    model: Math.min(2, peek.labels.length)
                    Item {
                        required property int index
                        width: peek.width - peek.connector - 4
                        height: peek.rowH
                        readonly property color dot: peek.colors[index] || pillTheme.chevron
                        Rectangle {
                            anchors.fill: parent; anchors.margins: 1
                            radius: 10
                            color: rowMouse.containsMouse ? pillTheme.fill_hover : pillTheme.fill
                            border.width: 1; border.color: pillTheme.edge
                            Behavior on color { ColorAnimation { duration: 120 } }
                            Rectangle {
                                x: 9; anchors.verticalCenter: parent.verticalCenter
                                width: 6; height: 6; radius: 3
                                color: parent.parent.dot
                            }
                            Text {
                                x: 21; width: parent.width - 30
                                anchors.verticalCenter: parent.verticalCenter
                                text: peek.labels[index]
                                color: pillTheme.text; elide: Text.ElideRight
                                font.pixelSize: 11; font.weight: Font.DemiBold
                            }
                        }
                        MouseArea {
                            id: rowMouse
                            anchors.fill: parent; hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: if (stack.peekPill) pills.select(stack.peekPill.pillId, index)
                        }
                    }
                }
            }
        }
    }
}
