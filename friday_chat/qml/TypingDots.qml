import QtQuick

// Three softly bouncing dots (render-thread animators).
Row {
    id: dots
    property color color: chat.muted
    property bool running: visible
    spacing: 5
    Repeater {
        model: 3
        delegate: Rectangle {
            id: dot
            required property int index
            width: 6; height: 6; radius: 3
            color: dots.color
            opacity: 0.35
            SequentialAnimation {
                running: dots.running
                loops: Animation.Infinite
                PauseAnimation { duration: dot.index * 160 }
                ParallelAnimation {
                    OpacityAnimator { target: dot; from: 0.35; to: 1; duration: 320; easing.type: Easing.OutQuad }
                    YAnimator { target: dot; from: 0; to: -4; duration: 320; easing.type: Easing.OutQuad }
                }
                ParallelAnimation {
                    OpacityAnimator { target: dot; from: 1; to: 0.35; duration: 320; easing.type: Easing.InQuad }
                    YAnimator { target: dot; from: -4; to: 0; duration: 320; easing.type: Easing.InQuad }
                }
                PauseAnimation { duration: (2 - dot.index) * 160 + 260 }
            }
        }
    }
}
