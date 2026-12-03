import QtQuick
import QtQuick.Controls.Basic

// "Friday needs you to sign in" -- shown while Friday waits for the user to
// sign in on his tab (control.request_user_login). What the user types is
// saved to Settings > Profile > Web passwords when "Save" is ticked.
Rectangle {
    id: bar
    objectName: "loginBar"
    readonly property var req: backend.loginRequest
    readonly property bool shown: !!req.active
    readonly property color accentC: theme.accent
    height: shown ? 58 : 0
    visible: height > 0.5
    clip: true
    color: Qt.rgba(accentC.r, accentC.g, accentC.b, 0.10)
    Behavior on height { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } }

    Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 1; color: theme.border_soft }

    Row {
        id: info
        anchors { left: parent.left; leftMargin: 16; verticalCenter: parent.verticalCenter }
        spacing: 12
        Rectangle {
            width: 30; height: 30; radius: 15
            anchors.verticalCenter: parent.verticalCenter
            color: Qt.rgba(bar.accentC.r, bar.accentC.g, bar.accentC.b, 0.22)
            Icon { anchors.centerIn: parent; name: "lock"; size: 15; color: theme.accent }
        }
        Column {
            anchors.verticalCenter: parent.verticalCenter
            spacing: 2
            width: Math.max(120, bar.width - actions.width - 110)
            Text {
                objectName: "loginTitle"
                width: parent.width
                text: "Sign in to " + (bar.req.host || "this site")
                color: theme.fg_bright
                font.pixelSize: 13
                font.bold: true
                elide: Text.ElideRight
            }
            Text {
                objectName: "loginReason"
                visible: !!bar.req.reason
                width: parent.width
                text: bar.req.reason ? (bar.req.reason.charAt(0).toUpperCase() + bar.req.reason.slice(1)) : ""
                color: theme.fg_dim
                font.pixelSize: 12
                elide: Text.ElideRight
            }
        }
    }

    Row {
        id: actions
        anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter }
        spacing: 8

        // "Save to Profile" -- on by default
        Rectangle {
            objectName: "loginSaveToggle"
            visible: !!bar.req.canSave
            anchors.verticalCenter: parent.verticalCenter
            height: 30; radius: 15
            width: saveRow.implicitWidth + 22
            color: saveMouse.containsMouse ? theme.hover : "transparent"
            border.width: 1
            border.color: theme.border
            Row {
                id: saveRow
                anchors.centerIn: parent
                spacing: 7
                Rectangle {
                    width: 15; height: 15; radius: 4
                    anchors.verticalCenter: parent.verticalCenter
                    color: bar.req.save ? theme.accent : "transparent"
                    border.width: 1.5
                    border.color: bar.req.save ? theme.accent : theme.fg_faint
                    Text {
                        anchors.centerIn: parent
                        visible: !!bar.req.save
                        text: "\u2713"
                        color: theme.editor
                        font.pixelSize: 11
                        font.bold: true
                    }
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Save login"
                    color: theme.fg
                    font.pixelSize: 12
                }
            }
            MouseArea {
                id: saveMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: backend.setLoginSave(!bar.req.save)
            }
        }

        Rectangle {
            objectName: "loginDoneButton"
            anchors.verticalCenter: parent.verticalCenter
            height: 30; radius: 15
            width: doneText.implicitWidth + 28
            color: doneMouse.containsMouse ? theme.accent_hover : theme.accent
            Text { id: doneText; anchors.centerIn: parent; text: "I'm signed in"; color: theme.editor; font.pixelSize: 12; font.bold: true }
            MouseArea { id: doneMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: backend.loginDone() }
        }

        Rectangle {
            objectName: "loginCancelButton"
            anchors.verticalCenter: parent.verticalCenter
            height: 30; radius: 15
            width: cancelText.implicitWidth + 24
            color: cancelMouse.containsMouse ? theme.hover : "transparent"
            border.width: 1
            border.color: theme.border
            Text { id: cancelText; anchors.centerIn: parent; text: "Cancel"; color: theme.fg; font.pixelSize: 12 }
            MouseArea { id: cancelMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: backend.loginCancel() }
        }
    }
}
