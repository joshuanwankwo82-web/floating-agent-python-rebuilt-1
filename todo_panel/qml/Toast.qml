import QtQuick

// Bottom-centre notice with an optional action ("Undo"). show(text, action, cb)
Rectangle {
    id: toast
    property string text: ""
    property string action: ""
    property var actionCb: null
    objectName: "toast"

    function show(t, a, cb) {
        text = t; action = a || ""; actionCb = cb || null
        state = "shown"
        timer.restart()
    }
    function hide() { state = "" }

    width: Math.min(parent.width - 40, row.implicitWidth + 32)
    height: 40
    radius: 20
    color: theme.fg
    anchors.horizontalCenter: parent.horizontalCenter
    y: parent.height + 10
    opacity: 0
    visible: opacity > 0.01
    z: 50

    states: State {
        name: "shown"
        PropertyChanges { target: toast; y: toast.parent.height - toast.height - 18; opacity: 1 }
    }
    transitions: Transition {
        NumberAnimation { properties: "y,opacity"; duration: 220; easing.type: Easing.OutCubic }
    }

    Timer { id: timer; interval: 5000; onTriggered: toast.hide() }
    HoverHandler { onHoveredChanged: hovered ? timer.stop() : timer.restart() }

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 14
        Text {
            text: toast.text
            color: theme.editor
            font.pixelSize: 13
            anchors.verticalCenter: parent.verticalCenter
            elide: Text.ElideRight
            width: Math.min(implicitWidth, toast.parent.width - 160)
        }
        Rectangle {
            visible: toast.action.length > 0
            width: actLbl.implicitWidth + 18; height: 26; radius: 13
            color: actHov.hovered ? Qt.rgba(0.5, 0.5, 0.5, 0.25) : "transparent"
            anchors.verticalCenter: parent.verticalCenter
            Text {
                id: actLbl
                anchors.centerIn: parent
                text: toast.action
                color: theme.editor
                font.pixelSize: 13
                font.bold: true
            }
            HoverHandler { id: actHov; cursorShape: Qt.PointingHandCursor }
            TapHandler {
                onTapped: { var cb = toast.actionCb; toast.hide(); if (cb) cb() }
            }
        }
    }
}
