import QtQuick
import QtQuick.Controls.Basic

// A quiet square icon button: hover tint, press scale, optional tooltip.
Rectangle {
    id: btn
    property string iconName: "plus"
    property string tip: ""
    property real iconSize: 16
    property bool danger: false
    property bool active: false
    property color iconColor: hover.hovered ? (danger ? theme.danger : theme.fg) : theme.fg_dim
    signal clicked()

    implicitWidth: 30
    implicitHeight: 30
    radius: 8
    color: active ? theme.hover
         : hover.hovered ? (danger ? Qt.rgba(0.85, 0.35, 0.35, 0.14) : theme.hover) : "transparent"
    opacity: enabled ? 1 : 0.4
    scale: tap.pressed ? 0.9 : 1
    Behavior on color { ColorAnimation { duration: 130 } }
    Behavior on scale { NumberAnimation { duration: 100; easing.type: Easing.OutCubic } }

    Icon {
        anchors.centerIn: parent
        name: btn.iconName
        size: btn.iconSize
        color: btn.iconColor
        Behavior on color { ColorAnimation { duration: 130 } }
    }

    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
    TapHandler { id: tap; gesturePolicy: TapHandler.ReleaseWithinBounds; onTapped: btn.clicked() }

    ToolTip.visible: tip.length > 0 && hover.hovered
    ToolTip.delay: 600
    ToolTip.text: tip
}
