import QtQuick
import QtQuick.Effects

// Round avatar: the Profile photo when there is one, otherwise initials.
Item {
    id: av
    property string source: ""
    property string initials: ""
    property real size: 28
    property color fill: chat.selected
    property color ink: chat.accent
    implicitWidth: size
    implicitHeight: size

    Rectangle {
        id: disc
        anchors.fill: parent
        radius: width / 2
        color: av.fill
        border.color: chat.border
        Text {
            anchors.centerIn: parent
            visible: photo.status !== Image.Ready
            text: av.initials.length ? av.initials : "Y"
            color: av.ink
            font.pixelSize: Math.round(av.size * 0.4)
            font.bold: true
        }
    }
    Image {
        id: photo
        readonly property bool roundCrop: GraphicsInfo.api !== GraphicsInfo.Software
        anchors.fill: parent
        // software renderer: no mask -> keep the square inside the circle
        anchors.margins: roundCrop ? 0 : Math.round(av.size * 0.1464)
        source: av.source
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        sourceSize: Qt.size(av.size * 2, av.size * 2)
        opacity: status === Image.Ready ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 240 } }
        layer.enabled: roundCrop && status === Image.Ready
        layer.effect: MultiEffect {
            maskEnabled: true
            maskSource: mask
            maskThresholdMin: 0.5
            maskSpreadAtMin: 1.0
        }
    }
    Item {
        id: mask
        anchors.fill: parent
        layer.enabled: true
        visible: false
        Rectangle { anchors.fill: parent; radius: width / 2; color: "black" }
    }
}
