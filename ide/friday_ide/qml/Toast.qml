import QtQuick

// Brief status notices (ide.toast(text)).
Rectangle {
    id: toast
    property string text: ide.state.toast
    radius: 8
    color: ide.colors.panel
    border.color: ide.colors.border
    width: label.implicitWidth + 28
    height: 32
    opacity: 0
    visible: opacity > 0
    z: 50
    onTextChanged: if (text !== "") { opacity = 1; hideTimer.restart() }
    Behavior on opacity { NumberAnimation { duration: 160 } }
    Text {
        id: label
        anchors.centerIn: parent
        text: toast.text
        color: ide.colors.fg
        font.pixelSize: 12
    }
    Timer { id: hideTimer; interval: 2600; onTriggered: toast.opacity = 0 }
}
