import QtQuick
import QtQuick.Controls.Basic

// Friday-styled on/off switch: the knob glides across with a little
// stretch while it moves, and the track fades to the accent colour.
Switch {
    id: control
    hoverEnabled: true
    padding: 0
    focusPolicy: Qt.TabFocus
    property color onColor: theme.accent
    implicitWidth: 40
    implicitHeight: 22

    indicator: Rectangle {
        id: track
        implicitWidth: 40
        implicitHeight: 22
        x: control.leftPadding
        y: (control.height - height) / 2
        radius: height / 2
        color: control.checked ? control.onColor
             : (control.hovered ? theme.hover : theme.input)
        border.width: control.checked ? 0 : 1
        border.color: control.visualFocus ? theme.accent : theme.border
        opacity: control.enabled ? 1 : 0.45
        Behavior on color { ColorAnimation { duration: 180 } }
        Behavior on opacity { NumberAnimation { duration: 160 } }

        Rectangle {
            id: knob
            readonly property real travel: track.width - 6 - width
            width: (control.pressed ? 20 : 16)
            height: 16
            radius: 8
            y: 3
            x: 3 + (control.checked ? travel : 0)
            color: control.checked ? theme.editor : theme.fg_dim
            Behavior on x { NumberAnimation { duration: 220; easing.type: Easing.OutBack; easing.overshoot: 1.6 } }
            Behavior on width { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
            Behavior on color { ColorAnimation { duration: 180 } }
        }
    }

    contentItem: Item { implicitWidth: 0; implicitHeight: 22 }
}
