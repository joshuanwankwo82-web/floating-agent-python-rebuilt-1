// Friday's floating circle -- every visual state and the transitions
// between them. Python (agent_overlay.CircleOverlay) owns the window,
// the mouse and the state machine; it only sets `friday.*` below:
//   friday.state    "idle" | "listening" | "loading" | "responding"
//   friday.pressed  left button held on it
//   friday.error    the last reply failed (responding turns red)
//   friday.working  a minimized panel is mid-task (orange ring when idle)
import QtQuick

Item {
    id: root
    width: 52; height: 52

    // ---- tunables (the old QPainter values) ------------------------------
    readonly property real baseDiameter: friday.baseDiameter
    readonly property real activeScale: friday.activeScale
    readonly property real borderWidth: 2.2
    readonly property color fillColor: Qt.rgba(20 / 255, 20 / 255, 24 / 255, 0.55)
    readonly property color white: Qt.rgba(1, 1, 1, 0.82)
    readonly property color blue: "#3b82f6"
    readonly property color green: "#2ecc71"
    readonly property color red: "#e74c3c"
    readonly property color orange: "#e8a33d"
    readonly property color icon: Qt.rgba(1, 1, 1, 0.92)

    readonly property string state_: friday.state
    readonly property bool idle: state_ === "idle"
    readonly property bool listening: state_ === "listening"
    readonly property bool loading: state_ === "loading"
    readonly property bool responding: state_ === "responding"
    readonly property bool workingRing: idle && friday.working
    readonly property bool big: listening || responding

    readonly property color accent: listening ? blue
                                  : responding ? (friday.error ? red : green)
                                  : workingRing ? orange
                                  : white

    // ---- size: springs between rest and active, squeezes while pressed ----
    property real scaleFactor: (big ? activeScale : 1.0)
                               * (friday.pressed ? 0.9 : 1.0)
    Behavior on scaleFactor {
        SpringAnimation { spring: 4.2; damping: 0.32; epsilon: 0.002 }
    }
    property real diameter: baseDiameter * scaleFactor * intro

    // pop in when Friday starts
    property real intro: 0
    NumberAnimation on intro {
        from: 0; to: 1; duration: 520; easing.type: Easing.OutBack; easing.overshoot: 2.2
    }

    // ---- soft halo in the state colour --------------------------------------
    Repeater {
        model: 3
        Rectangle {
            required property int index
            anchors.centerIn: parent
            width: root.diameter + 4 + index * 4
            height: width
            radius: width / 2
            color: "transparent"
            border.width: 2
            border.color: root.accent
            opacity: (root.idle && !root.workingRing ? 0.0
                      : (0.16 - index * 0.05)) * root.glowPulse
            Behavior on opacity { NumberAnimation { duration: 260 } }
            Behavior on border.color { ColorAnimation { duration: 260 } }
        }
    }
    property real glowPulse: 1.0
    SequentialAnimation on glowPulse {
        running: root.big || root.loading || root.workingRing
        loops: Animation.Infinite
        NumberAnimation { to: 0.55; duration: 900; easing.type: Easing.InOutSine }
        NumberAnimation { to: 1.0; duration: 900; easing.type: Easing.InOutSine }
        onRunningChanged: if (!running) root.glowPulse = 1.0
    }

    // ---- listening: sonar ripples --------------------------------------------
    Repeater {
        model: 2
        Rectangle {
            id: ripple
            required property int index
            anchors.centerIn: parent
            property real grow: 0
            width: root.diameter * (1 + grow * 0.55)
            height: width
            radius: width / 2
            color: "transparent"
            border.width: 1.4
            border.color: root.blue
            opacity: root.listening ? (1 - grow) * 0.45 : 0
            visible: opacity > 0.01
            SequentialAnimation on grow {
                running: root.listening
                loops: Animation.Infinite
                PauseAnimation { duration: ripple.index * 800 }
                NumberAnimation { from: 0; to: 1; duration: 1600; easing.type: Easing.OutCubic }
            }
        }
    }

    // ---- the disc --------------------------------------------------------------
    Rectangle {
        id: disc
        anchors.centerIn: parent
        width: root.diameter
        height: width
        radius: width / 2
        color: root.fillColor
        border.width: root.loading || root.workingRing ? 0 : root.borderWidth
        border.color: root.accent
        Behavior on border.color { ColorAnimation { duration: 240; easing.type: Easing.OutCubic } }

        // subtle glassy highlight
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            y: parent.height * 0.1
            width: parent.width * 0.62
            height: parent.height * 0.36
            radius: height / 2
            color: Qt.rgba(1, 1, 1, 0.07)
        }
    }

    // ---- loading / working: a rotating arc with a fading tail ----------------
    Canvas {
        id: spinner
        anchors.centerIn: parent
        width: Math.max(8, root.diameter)
        height: width
        property color tint: root.loading ? root.white : root.orange
        opacity: root.loading || root.workingRing ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { NumberAnimation { duration: 220 } }
        onTintChanged: requestPaint()
        onWidthChanged: requestPaint()
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            var r = width / 2 - root.borderWidth / 2 - 0.3
            var steps = 24
            var span = Math.PI * 1.5                       // 270 degrees
            ctx.lineCap = "round"
            ctx.lineWidth = root.borderWidth
            for (var i = 0; i < steps; ++i) {
                var a0 = -Math.PI / 2 + span * i / steps
                var a1 = -Math.PI / 2 + span * (i + 1) / steps + 0.02
                ctx.strokeStyle = Qt.rgba(tint.r, tint.g, tint.b, 0.12 + 0.88 * (i + 1) / steps)
                ctx.beginPath()
                ctx.arc(width / 2, height / 2, r, a0, a1, false)
                ctx.stroke()
            }
        }
        RotationAnimator on rotation {
            from: 0; to: 360
            duration: root.workingRing ? 1500 : 1050
            loops: Animation.Infinite
            running: spinner.visible
        }
    }

    // ---- listening: a waveform that grows out of a flat line -------------------
    Canvas {
        id: wave
        anchors.centerIn: parent
        width: root.diameter
        height: width
        opacity: root.listening ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { NumberAnimation { duration: 200 } }
        property real phase: 0
        property real ramp: 0
        NumberAnimation on phase {
            running: wave.visible
            from: 0; to: Math.PI * 2; duration: 1150; loops: Animation.Infinite
        }
        NumberAnimation on ramp {
            id: rampAnim
            running: false
            from: 0; to: 1; duration: 700; easing.type: Easing.OutCubic
        }
        Connections {
            target: root
            function onListeningChanged() { if (root.listening) { wave.ramp = 0; rampAnim.restart() } }
        }
        onPhaseChanged: requestPaint()
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            var d = width
            var lineW = d * 0.62
            var amp = d * 0.17 * ramp
            ctx.lineWidth = Math.max(1.6, d * 0.045)
            ctx.lineCap = "round"
            ctx.lineJoin = "round"
            ctx.strokeStyle = root.icon
            ctx.beginPath()
            var n = 32
            for (var i = 0; i <= n; ++i) {
                var t = i / n
                var x = d / 2 - lineW / 2 + t * lineW
                var y = d / 2 + amp * Math.sin(Math.PI * t) * Math.sin(6.0 * t + phase * 2.2)
                if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y)
            }
            ctx.stroke()
        }
    }

    // ---- responding: equalizer bars ---------------------------------------------
    Row {
        id: eq
        anchors.centerIn: parent
        readonly property real d: root.diameter
        spacing: d * 0.035
        opacity: root.responding ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { NumberAnimation { duration: 220 } }
        readonly property var envelope: [0.40, 0.65, 0.85, 1.00, 0.85, 0.65, 0.40]
        property real t: 0
        NumberAnimation on t {
            running: eq.visible
            from: 0; to: Math.PI * 2; duration: 2200; loops: Animation.Infinite
        }
        Repeater {
            model: 7
            Rectangle {
                required property int index
                readonly property real wobble: Math.abs(Math.sin(eq.t * 2.2 + index * 0.9)) * 0.5 + 0.5
                width: eq.d * 0.09
                height: Math.max(width, eq.envelope[index] * eq.d * 0.60 * wobble)
                anchors.verticalCenter: parent.verticalCenter
                radius: width / 2
                color: root.icon
            }
        }
    }
}
