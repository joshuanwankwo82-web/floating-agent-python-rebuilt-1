import QtQuick
import QtQuick.Controls.Basic

// One kanban card: checkbox + title, a notes preview, tags (due, reminder,
// list, subtasks) and a subtask progress bar. Click = details, right-click or
// ··· = quick menu, drag = move (Board.qml draws the ghost and does the drop).
Item {
    id: card
    required property int index
    required property int taskId
    required property string text
    required property bool done
    required property string priority
    required property string dueLabel
    required property string dueState
    required property string listName
    required property bool hasNotes
    required property string notes
    required property int subCount
    required property int subDone
    required property bool remind
    required property string column
    property var ui
    property var board

    objectName: "card_" + taskId
    // width from the view itself (bound at creation, like the list rows)
    width: ListView.view ? ListView.view.width : 240
    height: body.height
    // fade in on arrival (the card's own animation, not a ListView add
    // transition -- those freeze the layout if the card's height settles
    // late). Started on the next turn of the event loop: delegates are made
    // while the view lays out inside a frame, and an animation started there
    // doesn't keep the threaded render loop ticking.
    // No enter fade and no ListView transitions: both raced the row diffs
    // (gaps, and cards stuck invisible at opacity 0). Cards just appear.

    readonly property bool dragging: !!board && board.dragId === taskId
    readonly property bool selected: !!ui && ui.selectedTask === taskId
    readonly property color prioColor: ui ? ui.priorityColor(priority) : theme.fg_dim
    readonly property color dueColor: dueState === "overdue" ? theme.danger
                                    : dueState === "today" ? theme.accent
                                    : dueState === "soon" ? theme.warn : theme.fg_dim
    readonly property bool hasTags: dueLabel.length > 0 || listName.length > 0 || subCount > 0

    function alpha(c, a) { var k = Qt.lighter(c, 1.0); return Qt.rgba(k.r, k.g, k.b, a) }

    Component.onDestruction: if (drag.active && board && board.dragId === taskId) board.cancelDrag()

    Rectangle {
        id: body
        width: parent.width
        height: content.implicitHeight + 24
        radius: 10
        color: card.selected ? theme.hover : theme.editor
        border.width: 1
        border.color: card.selected ? theme.accent : hov.hovered ? theme.border : theme.border_soft
        opacity: card.dragging ? 0.35 : 1
        scale: tap.pressed && !card.dragging ? 0.985 : 1
        Behavior on color { ColorAnimation { duration: 120 } }
        Behavior on border.color { ColorAnimation { duration: 120 } }
        Behavior on opacity { NumberAnimation { duration: 120 } }
        Behavior on scale { NumberAnimation { duration: 100 } }

        // priority stripe
        Rectangle {
            visible: card.priority.length > 0 && !card.done
            x: 0; y: 10
            width: 3; height: parent.height - 20; radius: 2
            color: card.prioColor
        }

        Column {
            id: content
            anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: 12; rightMargin: 10; topMargin: 12 }
            spacing: 8

            Item {
                width: parent.width
                height: Math.max(box.height, title.implicitHeight)
                Rectangle {
                    id: box
                    objectName: "cardCheckbox"
                    width: 18; height: 18; radius: 9
                    y: 1
                    color: card.done ? theme.accent : boxHov.hovered ? card.alpha(card.prioColor, 0.16) : "transparent"
                    border.width: card.done ? 0 : 2
                    border.color: card.priority.length ? card.prioColor : (boxHov.hovered ? theme.fg_dim : theme.fg_faint)
                    scale: boxTap.pressed ? 0.85 : 1
                    Behavior on color { ColorAnimation { duration: 160 } }
                    Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutBack } }
                    Icon {
                        anchors.centerIn: parent
                        name: "check"; size: 12; weight: 2.8
                        color: card.done ? theme.editor : card.prioColor
                        opacity: card.done ? 1 : boxHov.hovered ? 0.7 : 0
                    }
                    HoverHandler { id: boxHov; cursorShape: Qt.PointingHandCursor }
                    TapHandler { id: boxTap; gesturePolicy: TapHandler.ReleaseWithinBounds; onTapped: backend.toggleDone(card.taskId) }
                }
                Text {
                    id: title
                    objectName: "cardTitle"
                    anchors { left: box.right; leftMargin: 9; right: parent.right; rightMargin: 24 }
                    text: card.text
                    wrapMode: Text.Wrap
                    maximumLineCount: 3
                    elide: Text.ElideRight
                    color: card.done ? theme.fg_faint : theme.fg
                    font.pixelSize: 13
                    font.bold: !card.done
                    font.strikeout: card.done
                    lineHeight: 1.1
                }
            }

            Text {
                visible: card.hasNotes && !card.done
                x: 27
                width: parent.width - 27
                text: card.notes.split("\n")[0]
                wrapMode: Text.Wrap
                maximumLineCount: 2
                elide: Text.ElideRight
                color: theme.fg_dim
                font.pixelSize: 12
            }

            Flow {
                visible: card.hasTags
                x: 27
                width: parent.width - 27
                spacing: 6
                Tag {
                    visible: card.dueLabel.length > 0
                    iconName: card.dueState === "text" ? "note" : "calendar"
                    label: card.dueLabel
                    tint: card.done ? theme.fg_faint : card.dueColor
                    extraIcon: card.remind && !card.done ? "bell" : ""
                }
                Tag { visible: card.listName.length > 0; iconName: "list"; label: card.listName }
                Tag {
                    visible: card.subCount > 0
                    iconName: "subtask"
                    label: card.subDone + "/" + card.subCount
                    tint: card.subDone === card.subCount ? theme.success : theme.fg_dim
                }
                Tag { visible: card.hasNotes && card.done; iconName: "note"; label: "" }
            }

            // subtask progress
            Rectangle {
                visible: card.subCount > 0 && !card.done
                x: 27
                width: parent.width - 27
                height: 4
                radius: 2
                color: theme.border_soft
                Rectangle {
                    height: parent.height
                    radius: 2
                    width: parent.width * (card.subCount ? card.subDone / card.subCount : 0)
                    color: card.subDone === card.subCount ? theme.success : theme.accent
                    Behavior on width { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                }
            }
        }

        IconButton {
            id: more
            objectName: "cardMenu"
            anchors { right: parent.right; top: parent.top; rightMargin: 4; topMargin: 6 }
            implicitWidth: 26; implicitHeight: 26
            iconName: "more"
            tip: "More"
            opacity: hov.hovered || card.selected ? 1 : 0
            visible: opacity > 0.01 && !card.dragging
            Behavior on opacity { NumberAnimation { duration: 120 } }
            onClicked: card.ui.openRowMenu(card.taskId, more, 0, more.height + 2)
        }

        HoverHandler { id: hov; cursorShape: card.dragging ? Qt.ClosedHandCursor : Qt.PointingHandCursor }
        TapHandler {
            id: tap
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            onTapped: (point, button) => {
                if (button === Qt.RightButton) card.ui.openRowMenu(card.taskId, body, point.position.x, point.position.y)
                else card.ui.openTask(card.taskId, false)
            }
        }
        DragHandler {
            id: drag
            objectName: "cardDrag"
            target: null
            onActiveChanged: {
                if (active) card.board.startDrag(card, centroid.scenePressPosition, centroid.scenePosition)
                else card.board.endDrag()
            }
            onCentroidChanged: if (active) card.board.updateDrag(centroid.scenePosition.x, centroid.scenePosition.y)
        }
    }

    component Tag: Rectangle {
        id: tag
        property string iconName
        property string label
        property string extraIcon: ""
        property color tint: theme.fg_dim
        height: 22
        width: tagRow.implicitWidth + 12
        radius: 6
        color: Qt.rgba(tint.r, tint.g, tint.b, 0.12)
        Row {
            id: tagRow
            anchors.centerIn: parent
            spacing: 4
            Icon { name: tag.iconName; size: 12; color: tag.tint; anchors.verticalCenter: parent.verticalCenter }
            Text {
                visible: tag.label.length > 0
                text: tag.label
                color: tag.tint
                font.pixelSize: 11
                font.bold: true
                anchors.verticalCenter: parent.verticalCenter
            }
            Icon { visible: tag.extraIcon.length > 0; name: tag.extraIcon; size: 12; color: tag.tint; anchors.verticalCenter: parent.verticalCenter }
        }
    }
}
