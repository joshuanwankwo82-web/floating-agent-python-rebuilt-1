import QtQuick

// A small notice that slides up, stays ~3 s and fades away.
Rectangle {
    id: toast
    objectName: "toast"
    property string text: ""
    property bool shown: false
    function show(t) {
        text = t
        shown = true
        timer.restart()
    }
    width: Math.min(label.implicitWidth + 32, parent ? parent.width - 48 : 420)
    height: label.implicitHeight + 18
    radius: 11
    color: chat.surface
    border.color: chat.border
    opacity: shown ? 1 : 0
    visible: opacity > 0.01
    transform: Translate { y: toast.shown ? 0 : 10; Behavior on y { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } } }
    Behavior on opacity { NumberAnimation { duration: 220 } }

    Text {
        id: label
        anchors.centerIn: parent
        width: Math.min(implicitWidth, toast.parent ? toast.parent.width - 80 : 400)
        text: toast.text
        color: chat.body
        font.pixelSize: 12
        wrapMode: Text.WordWrap
        horizontalAlignment: Text.AlignHCenter
    }
    Timer { id: timer; interval: 3000; onTriggered: toast.shown = false }
    TapHandler { onTapped: toast.shown = false }
}
