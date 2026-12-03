import QtQuick
import QtQuick.Controls.Basic

// A quiet square icon button: hover tint, press scale, optional tooltip.
Rectangle {
    id: btn
    property string iconName: "spark"
    property string tip: ""
    property real iconSize: 18
    property color iconColor: hover.hovered ? chat.text : chat.secondary
    property color hoverColor: chat.hover
    property bool active: false
    signal clicked()

    implicitWidth: 34
    implicitHeight: 34
    radius: 10
    color: active ? chat.selected : hover.hovered ? hoverColor : "transparent"
    opacity: enabled ? 1 : 0.4
    scale: tap.pressed ? 0.92 : 1
    Behavior on color { ColorAnimation { duration: 140 } }
    Behavior on scale { NumberAnimation { duration: 110; easing.type: Easing.OutCubic } }
    Behavior on opacity { NumberAnimation { duration: 160 } }

    Icon {
        anchors.centerIn: parent
        name: btn.iconName
        size: btn.iconSize
        color: btn.iconColor
        Behavior on color { ColorAnimation { duration: 140 } }
    }

    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
    TapHandler { id: tap; onTapped: btn.clicked() }

    ToolTip.visible: tip.length > 0 && hover.hovered
    ToolTip.delay: 550
    ToolTip.text: tip
}
