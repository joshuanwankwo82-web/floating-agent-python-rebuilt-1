import QtQuick

// A small rounded pill with an icon and a label, used in the add bar and
// the task editor (due date, priority, list, reminder).
Rectangle {
    id: chip
    property string iconName: ""
    property string label: ""
    property color tint: theme.fg_dim
    property bool set: false            // filled look when a value is chosen
    property bool clearable: false
    signal clicked()
    signal cleared()

    implicitHeight: 28
    implicitWidth: row.implicitWidth + 18
    radius: 14
    color: set ? Qt.rgba(tint.r, tint.g, tint.b, 0.14)
         : hover.hovered ? theme.hover : "transparent"
    border.width: 1
    border.color: set ? Qt.rgba(tint.r, tint.g, tint.b, 0.45) : theme.border
    scale: tap.pressed ? 0.95 : 1
    Behavior on color { ColorAnimation { duration: 140 } }
    Behavior on border.color { ColorAnimation { duration: 140 } }
    Behavior on scale { NumberAnimation { duration: 100 } }

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 6
        Icon {
            visible: chip.iconName.length > 0
            name: chip.iconName
            size: 14
            color: chip.set ? chip.tint : theme.fg_dim
            anchors.verticalCenter: parent.verticalCenter
        }
        Text {
            visible: chip.label.length > 0
            text: chip.label
            color: chip.set ? chip.tint : theme.fg_dim
            font.pixelSize: 12
            font.bold: true
            anchors.verticalCenter: parent.verticalCenter
        }
        Item {
            visible: chip.clearable && chip.set
            width: 14; height: 14
            anchors.verticalCenter: parent.verticalCenter
            Icon { anchors.centerIn: parent; name: "x"; size: 11; color: chip.tint }
            TapHandler { gesturePolicy: TapHandler.ReleaseWithinBounds; onTapped: chip.cleared() }
        }
    }

    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
    TapHandler { id: tap; gesturePolicy: TapHandler.ReleaseWithinBounds; onTapped: chip.clicked() }
}
