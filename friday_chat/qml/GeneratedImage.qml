import QtQuick
import QtQuick.Controls.Basic

// A picture the Image Generation engine made for this conversation, shown
// big and inline in Friday's reply. It "develops" in (fade + settle) once
// decoded; hovering reveals Open / Show in folder / Copy prompt. Falls back
// to the stored thumbnail when the file has moved.
Item {
    id: card
    objectName: "generatedImage"
    property string path: ""
    property string url: ""          // file: URL of the full-size render
    property string thumb: ""        // data: URI fallback
    property string prompt: ""
    property string engine: ""
    property string name: ""
    property real maxWidth: 460
    property bool fileMissing: false
    signal openRequested()
    signal revealRequested()
    signal copyPromptRequested()

    readonly property string source: (!fileMissing && url.length) ? url : thumb
    readonly property bool loaded: img.status === Image.Ready
    readonly property real ratio: loaded && img.implicitHeight > 0
                                  ? img.implicitWidth / img.implicitHeight : 1
    readonly property real frameW: Math.max(160, Math.min(maxWidth, 460))

    width: frameW
    height: frame.height + captionRow.height + 8

    opacity: 0
    scale: 0.96
    Component.onCompleted: { opacity = 1; scale = 1 }
    Behavior on opacity { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
    Behavior on scale { NumberAnimation { duration: 360; easing.type: Easing.OutCubic } }

    Rectangle {
        id: frame
        width: card.frameW
        height: Math.round((width - 12) / Math.max(0.3, Math.min(3.5, card.ratio))) + 12
        radius: 16
        color: chat.surface
        border.color: imgHover.hovered ? chat.focus : chat.border
        Behavior on border.color { ColorAnimation { duration: 160 } }
        Behavior on height { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } }

        // shimmer while the file decodes
        Item {
            anchors { fill: parent; margins: 6 }
            clip: true
            visible: !card.loaded
            Rectangle { anchors.fill: parent; radius: 11; color: chat.hover }
            Rectangle {
                id: sheen
                width: parent.width * 0.45
                height: parent.height
                opacity: 0.55
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0.0; color: "transparent" }
                    GradientStop { position: 0.5; color: chat.border }
                    GradientStop { position: 1.0; color: "transparent" }
                }
                XAnimator on x {
                    from: -sheen.width; to: sheen.parent.width
                    duration: 1300; loops: Animation.Infinite
                    running: sheen.visible
                }
            }
        }

        Image {
            id: img
            anchors { fill: parent; margins: 6 }
            source: card.source
            asynchronous: true
            fillMode: Image.PreserveAspectFit
            sourceSize.width: 1100
            smooth: true
            mipmap: true
            opacity: card.loaded ? 1 : 0
            scale: card.loaded ? 1 : 1.03
            Behavior on opacity { NumberAnimation { duration: 520; easing.type: Easing.OutCubic } }
            Behavior on scale { NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }
            onStatusChanged: if (status === Image.Error && !card.fileMissing && card.thumb.length) card.fileMissing = true
        }

        HoverHandler { id: imgHover; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: card.openRequested() }

        // hover actions
        Row {
            id: actions
            objectName: "generatedImageActions"
            anchors { top: parent.top; right: parent.right; margins: 14 }
            spacing: 6
            opacity: imgHover.hovered ? 1 : 0
            visible: opacity > 0.01
            Behavior on opacity { NumberAnimation { duration: 160 } }
            Repeater {
                model: [
                    { key: "open", icon: "expand", tip: "Open" },
                    { key: "folder", icon: "folder", tip: "Show in folder" },
                    { key: "prompt", icon: "copy", tip: "Copy prompt" }
                ]
                delegate: Rectangle {
                    required property var modelData
                    width: 30; height: 30; radius: 9
                    color: hh.hovered ? Qt.rgba(0.05, 0.05, 0.06, 0.92) : Qt.rgba(0.05, 0.05, 0.06, 0.72)
                    border.color: Qt.rgba(1, 1, 1, 0.12)
                    scale: th.pressed ? 0.92 : 1
                    Behavior on scale { NumberAnimation { duration: 110 } }
                    Icon { anchors.centerIn: parent; name: modelData.icon; size: 15; color: "#F2F2F2" }
                    HoverHandler { id: hh; cursorShape: Qt.PointingHandCursor }
                    TapHandler {
                        id: th
                        onTapped: modelData.key === "open" ? card.openRequested()
                                : modelData.key === "folder" ? card.revealRequested()
                                : card.copyPromptRequested()
                    }
                    ToolTip.visible: hh.hovered
                    ToolTip.delay: 400
                    ToolTip.text: modelData.tip
                }
            }
        }
    }

    Row {
        id: captionRow
        anchors { top: frame.bottom; topMargin: 8; left: frame.left; leftMargin: 4 }
        spacing: 6
        Icon { name: "image"; size: 12; color: chat.muted; anchors.verticalCenter: parent.verticalCenter }
        Text {
            anchors.verticalCenter: parent.verticalCenter
            width: Math.min(implicitWidth, card.frameW - 30)
            elide: Text.ElideRight
            text: "Image Generation" + (card.engine.length ? "  \u00b7  " + card.engine : "")
                  + (card.fileMissing ? "  \u00b7  preview (file moved)" : "")
            color: chat.muted
            font.pixelSize: 11
        }
    }
}
