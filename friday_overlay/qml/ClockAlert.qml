// An alarm, a date-log reminder or a To-do task falling due: a small card under the clock
// (or at the top of the screen when the clock is hidden) with Snooze and
// Dismiss. Python (clock.py) beeps and has Friday say it out loud.
import QtQuick
import QtQuick.Window

Window {
    id: alert
    objectName: "clockAlert"
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
           | Qt.NoDropShadowWindowHint | Qt.WindowDoesNotAcceptFocus
    color: "transparent"
    transientParent: null          // independent of the clock window (the alert must show while it is hidden)
    title: "Friday alarm"
    width: 300
    height: 104
    visible: clock.alertActive
    onVisibleChanged: if (visible) place()
    function place() {
        const p = clock.alertPos(width, height)
        x = p[0]; y = p[1]
    }

    readonly property var t: clock.theme

    Rectangle {
        id: cardBg
        anchors.fill: parent
        anchors.margins: 4
        radius: 12
        color: alert.t.panel
        border.color: alert.t.accent
        border.width: 1

        // bell, gently swinging
        Canvas {
            id: bell
            x: 14; y: 16; width: 26; height: 26
            property color tint: alert.t.accent
            onTintChanged: requestPaint()
            transformOrigin: Item.Top
            SequentialAnimation on rotation {
                running: alert.visible; loops: Animation.Infinite
                NumberAnimation { to: 14; duration: 140 }
                NumberAnimation { to: -14; duration: 280 }
                NumberAnimation { to: 0; duration: 140 }
                PauseAnimation { duration: 500 }
            }
            onPaint: {
                const c = getContext("2d"); c.reset()
                c.strokeStyle = tint; c.lineWidth = 2; c.lineJoin = "round"; c.lineCap = "round"
                c.beginPath()
                c.moveTo(5, 19); c.lineTo(21, 19)
                c.moveTo(7, 19); c.lineTo(7, 12)
                c.bezierCurveTo(7, 6, 19, 6, 19, 12); c.lineTo(19, 19)
                c.moveTo(13, 3.5); c.lineTo(13, 6)
                c.stroke()
                c.beginPath(); c.arc(13, 22, 2.2, 0, Math.PI); c.stroke()
            }
        }

        Column {
            x: 50; y: 12
            width: parent.width - 62
            spacing: 2
            Text {
                text: (clock.alertKind === "reminder" ? "Reminder"
                       : clock.alertKind === "task" ? "To-do" : "Alarm")
                      + "  ·  " + clock.alertTime
                color: alert.t.fg_dim
                font.pixelSize: 11
                font.weight: Font.DemiBold
            }
            Text {
                objectName: "alertTitle"
                width: parent.width
                text: clock.alertTitle
                color: alert.t.fg_bright
                font.pixelSize: 15
                font.weight: Font.Bold
                elide: Text.ElideRight
            }
        }

        Row {
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.margins: 10
            spacing: 6
            Repeater {
                model: clock.alertKind === "task"
                       ? [{ "label": "Snooze 5 min", "primary": false, "act": "snooze" },
                          { "label": "Dismiss", "primary": false, "act": "dismiss" },
                          { "label": "Done", "primary": true, "act": "done" }]
                       : [{ "label": "Snooze 5 min", "primary": false, "act": "snooze" },
                          { "label": "Dismiss", "primary": true, "act": "dismiss" }]
                Rectangle {
                    required property var modelData
                    objectName: "alert_" + modelData.act
                    width: btnText.implicitWidth + 22
                    height: 28
                    radius: 8
                    color: modelData.primary ? alert.t.accent
                                             : (btnMouse.containsMouse ? alert.t.hover : alert.t.input)
                    border.color: modelData.primary ? alert.t.accent : alert.t.border
                    Text {
                        id: btnText
                        anchors.centerIn: parent
                        text: parent.modelData.label
                        color: parent.modelData.primary ? alert.t.accentFg : alert.t.fg
                        font.pixelSize: 12
                        font.weight: Font.DemiBold
                    }
                    MouseArea {
                        id: btnMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: parent.modelData.act === "snooze" ? clock.snoozeAlert()
                                 : parent.modelData.act === "done" ? clock.completeAlert()
                                 : clock.dismissAlert()
                    }
                }
            }
        }
    }
}
