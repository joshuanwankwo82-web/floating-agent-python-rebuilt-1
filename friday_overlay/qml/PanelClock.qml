// Friday's panel clock: a small separate panel just above the open panel.
// Shown while a panel is on screen, gone the moment every panel is closed
// or minimized (Python, friday_overlay/clock.py, decides and anchors it;
// this file draws, animates and keeps the time). Follows Friday's theme
// (clock.theme). Right-click: the calendar menu (ClockMenu.qml).
//
// Look (the reference design): a rounded frame; on the left a card with a
// soft vertical gradient holding the time in heavy digits (AM/PM beside it
// in 12-hour mode); on the right the weekday, the day number and the month.
import QtQuick
import QtQuick.Window

Window {
    id: win
    flags: Qt.FramelessWindowHint | Qt.Tool
           | Qt.WindowDoesNotAcceptFocus | Qt.NoDropShadowWindowHint
    color: "transparent"
    title: "Friday clock"
    visible: false

    readonly property var t: clock.theme
    readonly property int margin: clock.margin
    readonly property int bh: clock.bodyHeight                   // clock height
    readonly property string face: Qt.platform.os === "windows" ? "Arial"
                                 : Qt.platform.os === "osx" ? "Helvetica Neue"
                                 : "Helvetica"

    // Python anchors the clock (panel's top centre) and sets its height;
    // the width follows the content.
    readonly property int bodyWidth: Math.ceil(card.x + card.width + dateCol.wanted)
    width: bodyWidth + 2 * margin
    height: bh + 2 * margin
    x: Math.round(clock.centerX - width / 2)
    y: clock.top - margin

    // ---- time -----------------------------------------------------------
    property var now: new Date()
    Timer {
        interval: 1000; repeat: true; triggeredOnStart: true
        running: win.visible
        onTriggered: win.now = new Date()
    }
    readonly property bool h24: clock.use24h
    readonly property string timeText: {
        const h = now.getHours(), m = now.getMinutes()
        const mm = (m < 10 ? "0" : "") + m
        if (h24) return (h < 10 ? "0" : "") + h + ":" + mm
        return ((h % 12) || 12) + ":" + mm
    }
    readonly property string meridiem: now.getHours() < 12 ? "AM" : "PM"

    // ---- show / hide: the same animation as the panels --------------------
    property bool shown: clock.shown
    onShownChanged: {
        if (shown) reveal()
        else { menu.close(); conceal() }
    }
    Component.onCompleted: if (shown) reveal()

    function reveal() {
        hideAnim.stop()
        if (!visible) {
            body.opacity = 0
            body.scale = 0.97
            now = new Date()
            visible = true
        }
        openAnim.start()
    }
    function conceal() {
        openAnim.stop()
        if (visible) hideAnim.start()
    }
    ParallelAnimation {
        id: openAnim
        OpacityAnimator { target: body; to: 1; duration: 200; easing.type: Easing.OutCubic }
        ScaleAnimator { target: body; to: 1; duration: 260; easing.type: Easing.OutCubic }
    }
    SequentialAnimation {
        id: hideAnim
        ParallelAnimation {
            OpacityAnimator { target: body; to: 0; duration: 150; easing.type: Easing.InCubic }
            ScaleAnimator { target: body; to: 0.97; duration: 150; easing.type: Easing.InCubic }
        }
        ScriptAction { script: win.visible = false }
    }

    // ---- the menu and the alarm alert (their own windows) -----------------
    ClockMenu { id: menu; clockWindow: win }
    ClockAlert { }
    Connections {
        target: clock
        function onMenuRequested() { if (win.visible) menu.toggle() }
    }

    // ---- the clock ------------------------------------------------------
    Item {
        id: body
        objectName: "clockBody"
        x: win.margin
        y: win.margin
        width: win.bodyWidth
        height: win.bh
        transformOrigin: Item.Bottom

        // soft drop shadow (layered, no blur effect needed)
        Repeater {
            model: 3
            Rectangle {
                required property int index
                readonly property real grow: (index + 1) * 2
                x: -grow / 2
                y: 2 + grow / 2
                width: body.width + grow
                height: body.height + grow / 2
                radius: frame.radius + grow / 2
                color: "#000000"
                opacity: win.t.shadow
            }
        }

        Rectangle {
            id: frame
            objectName: "clockFrame"
            anchors.fill: parent
            radius: Math.max(4, Math.round(win.bh * 0.12))
            gradient: Gradient {
                GradientStop { position: 0.0; color: win.t.frameTop }
                GradientStop { position: 0.10; color: win.t.frameMid }
                GradientStop { position: 1.0; color: win.t.frameBottom }
            }
            border.color: clock.alertActive ? win.t.accent : win.t.frameBorder
            border.width: clock.alertActive ? 2 : 1
            Behavior on border.color { ColorAnimation { duration: 160 } }

            // ringing: the frame pulses in the accent colour
            Rectangle {
                id: ringPulse
                anchors.fill: parent
                radius: frame.radius
                color: "transparent"
                border.color: win.t.accent
                border.width: 2
                opacity: 0
                SequentialAnimation on opacity {
                    running: clock.alertActive
                    loops: Animation.Infinite
                    NumberAnimation { to: 1; duration: 420; easing.type: Easing.OutQuad }
                    NumberAnimation { to: 0.15; duration: 420; easing.type: Easing.InQuad }
                    onRunningChanged: if (!running) ringPulse.opacity = 0
                }
            }

            // faint top highlight (the machined edge in the design)
            Rectangle {
                x: frame.radius; y: 1
                width: frame.width - 2 * frame.radius; height: 1
                color: "#ffffff"; opacity: win.t.frameHighlight
            }

            // time card
            Rectangle {
                id: card
                objectName: "clockCard"
                readonly property int pad: Math.max(3, Math.round(win.bh * 0.09))
                x: pad
                y: pad
                height: frame.height - 2 * pad
                width: Math.ceil(timeRow.width + 2 * Math.round(win.bh * 0.24))
                radius: Math.max(2, Math.round(win.bh * 0.06))
                gradient: Gradient {
                    GradientStop { position: 0.0; color: win.t.cardTop }
                    GradientStop { position: 0.55; color: win.t.cardMid }
                    GradientStop { position: 1.0; color: win.t.cardBottom }
                }
                border.color: win.t.cardBorder
                border.width: 1

                Rectangle {        // inner shade along the top: the card looks inset
                    x: 1; y: 1; width: card.width - 2; height: 2
                    radius: card.radius
                    color: "#000000"; opacity: win.t.cardShade
                }

                Row {
                    id: timeRow
                    anchors.centerIn: parent
                    spacing: Math.max(2, Math.round(win.bh * 0.07))
                    Text {
                        id: timeLabel
                        objectName: "clockTime"
                        text: win.timeText
                        color: win.t.digits
                        font.family: win.face
                        font.weight: Font.Bold
                        font.italic: false
                        font.pixelSize: Math.max(14, Math.round(card.height * 0.80))
                        font.letterSpacing: -Math.max(0.5, win.bh * 0.02)
                        renderType: Text.QtRendering
                    }
                    Text {
                        objectName: "clockMeridiem"
                        visible: !win.h24
                        anchors.baseline: timeLabel.baseline
                        text: win.meridiem
                        color: win.t.ampm
                        font.family: win.face
                        font.weight: Font.Bold
                        font.italic: false
                        font.pixelSize: Math.max(8, Math.round(win.bh * 0.21))
                    }
                }
            }

            // weekday / day / month
            Item {
                id: dateCol
                x: card.x + card.width
                width: wanted
                anchors.top: parent.top
                anchors.bottom: parent.bottom

                readonly property int smallPx: Math.max(8, Math.round(win.bh * 0.19))
                readonly property int bigPx: Math.max(12, Math.round(win.bh * 0.37))
                readonly property real wanted: Math.max(win.bh * 0.85,
                    Math.max(weekday.implicitWidth, dayNum.implicitWidth,
                             month.implicitWidth) + win.bh * 0.34)

                Column {
                    anchors.centerIn: parent
                    spacing: -1
                    Text {
                        id: weekday
                        objectName: "clockWeekday"
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: Qt.formatDate(win.now, "dddd")
                        color: win.t.label
                        font.family: win.face
                        font.weight: Font.Bold
                        font.italic: false
                        font.pixelSize: dateCol.smallPx
                    }
                    Text {
                        id: dayNum
                        objectName: "clockDay"
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: Qt.formatDate(win.now, "d")
                        color: win.t.day
                        font.family: win.face
                        font.weight: Font.Bold
                        font.italic: false
                        font.pixelSize: dateCol.bigPx
                        lineHeight: 0.92
                    }
                    Text {
                        id: month
                        objectName: "clockMonth"
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: Qt.formatDate(win.now, "MMMM")
                        color: win.t.label
                        font.family: win.face
                        font.weight: Font.Bold
                        font.italic: false
                        font.pixelSize: dateCol.smallPx
                    }
                }

                // a small dot when an alarm is set
                Rectangle {
                    objectName: "clockAlarmDot"
                    visible: clock.hasAlarm
                    width: Math.max(4, Math.round(win.bh * 0.11)); height: width
                    radius: width / 2
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: Math.max(3, Math.round(win.bh * 0.1))
                    color: win.t.accent
                }
            }
        }

        MouseArea {
            objectName: "clockMouse"
            anchors.fill: parent
            acceptedButtons: Qt.RightButton
            cursorShape: Qt.ArrowCursor
            onClicked: menu.toggle()
        }
    }
}
