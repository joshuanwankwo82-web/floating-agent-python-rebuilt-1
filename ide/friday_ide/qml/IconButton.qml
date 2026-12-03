import QtQuick
import QtQuick.Controls.Basic

// A flat square button with an Icon, hover fill and an optional tooltip.
Item {
    id: btn
    property string icon: "files"
    property string tip: ""
    property bool active: false
    readonly property bool hovered: hover.hovered
    property color iconColor: active ? ide.colors.fg_bright : (hover.hovered ? ide.colors.fg : ide.colors.fg_dim)
    property color hoverColor: ide.colors.hover
    property int iconSize: 16
    property real radius: 8
    signal clicked()
    implicitWidth: 26
    implicitHeight: 26

    Rectangle {
        anchors.fill: parent
        radius: btn.radius
        color: hover.hovered || btn.active ? btn.hoverColor : "transparent"
        Behavior on color { ColorAnimation { duration: 110 } }
    }
    Icon {
        anchors.centerIn: parent
        width: btn.iconSize; height: btn.iconSize
        name: btn.icon
        color: btn.iconColor
    }
    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
    TapHandler { onTapped: btn.clicked() }
    ToolTip.visible: tip !== "" && hover.hovered
    ToolTip.delay: 600
    ToolTip.text: tip
}
