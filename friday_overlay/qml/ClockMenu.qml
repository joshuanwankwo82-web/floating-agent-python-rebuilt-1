// The panel clock's right-click menu: a themed calendar with date logs
// (optionally reminding at a time), alarms, a stopwatch and the
// 12/24-hour switch. Data and ringing live in Python (clock.py /
// clock_data.py); this file is the view.
import QtQuick
import QtQuick.Window

Window {
    id: menu
    objectName: "clockMenu"
    flags: Qt.Tool | Qt.FramelessWindowHint
           | Qt.NoDropShadowWindowHint
    color: "transparent"
    transientParent: clockWindow
    title: "Friday clock menu"
    width: 344
    height: 520
    visible: false

    property var clockWindow: null
    readonly property var t: clock.theme
    readonly property bool h24: clock.use24h
    property string tab: "calendar"            // calendar | alarms | stopwatch

    // ---- open / close ---------------------------------------------------
    property bool wasActive: false
    function open() {
        const p = clock.menuPos(width, height)
        x = p[0]; y = p[1]
        now = new Date()
        viewYear = now.getFullYear(); viewMonth = now.getMonth()
        selected = new Date(now.getFullYear(), now.getMonth(), now.getDate())
        logError = ""; alarmError = ""
        panel.opacity = 0; panel.scale = 0.97
        visible = true
        raise()
        requestActivate()
        openAnim.restart()
    }
    function close() {
        wasActive = false
        visible = false
    }
    function toggle() { visible ? close() : open() }
    onActiveChanged: {
        if (active) wasActive = true
        else if (wasActive && visible) close()     // clicked elsewhere
    }
    ParallelAnimation {
        id: openAnim
        OpacityAnimator { target: panel; to: 1; duration: 160; easing.type: Easing.OutCubic }
        ScaleAnimator { target: panel; to: 1; duration: 200; easing.type: Easing.OutCubic }
    }

    // ---- time -----------------------------------------------------------
    property var now: new Date()
    Timer {
        interval: 250; repeat: true; running: menu.visible
        onTriggered: menu.now = new Date()
    }
    function pad2(n) { return (n < 10 ? "0" : "") + n }
    function iso(d) { return d.getFullYear() + "-" + pad2(d.getMonth() + 1) + "-" + pad2(d.getDate()) }
    function sameDay(a, b) {
        return a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth()
               && a.getDate() === b.getDate()
    }

    // ---- small themed controls ------------------------------------------
    component Ico: Canvas {
        property string name: ""
        property color tint: menu.t.fg
        width: 16; height: 16
        onTintChanged: requestPaint()
        onNameChanged: requestPaint()
        onPaint: {
            const c = getContext("2d"); c.reset()
            c.strokeStyle = tint; c.fillStyle = tint
            c.lineWidth = 1.8; c.lineCap = "round"; c.lineJoin = "round"
            const s = width / 16; c.scale(s, s)
            c.beginPath()
            if (name === "calendar") {
                c.rect(2, 3.5, 12, 10.5); c.moveTo(2, 7); c.lineTo(14, 7)
                c.moveTo(5.5, 2); c.lineTo(5.5, 5); c.moveTo(10.5, 2); c.lineTo(10.5, 5)
            } else if (name === "bell") {
                c.moveTo(3, 12); c.lineTo(13, 12); c.moveTo(4.3, 12); c.lineTo(4.3, 7.5)
                c.bezierCurveTo(4.3, 3.2, 11.7, 3.2, 11.7, 7.5); c.lineTo(11.7, 12)
                c.moveTo(6.6, 14.2); c.lineTo(9.4, 14.2)
            } else if (name === "stopwatch") {
                c.arc(8, 9.5, 5.2, 0, 2 * Math.PI); c.moveTo(8, 9.5); c.lineTo(8, 6.6)
                c.moveTo(6.4, 1.8); c.lineTo(9.6, 1.8); c.moveTo(12.3, 4.6); c.lineTo(13.4, 3.5)
            } else if (name === "left") {
                c.moveTo(10, 3); c.lineTo(5, 8); c.lineTo(10, 13)
            } else if (name === "right") {
                c.moveTo(6, 3); c.lineTo(11, 8); c.lineTo(6, 13)
            } else if (name === "up") {
                c.moveTo(4, 10); c.lineTo(8, 6); c.lineTo(12, 10)
            } else if (name === "down") {
                c.moveTo(4, 6); c.lineTo(8, 10); c.lineTo(12, 6)
            } else if (name === "close") {
                c.moveTo(4, 4); c.lineTo(12, 12); c.moveTo(12, 4); c.lineTo(4, 12)
            } else if (name === "plus") {
                c.moveTo(8, 3); c.lineTo(8, 13); c.moveTo(3, 8); c.lineTo(13, 8)
            }
            c.stroke()
        }
    }

    component Btn: Rectangle {
        id: btn
        property string label: ""
        property string icon: ""
        property bool primary: false
        property bool enabledState: true
        signal clicked()
        implicitWidth: row.implicitWidth + 20
        implicitHeight: 28
        radius: 8
        opacity: enabledState ? 1 : 0.45
        color: primary ? (bm.containsMouse && enabledState ? Qt.lighter(menu.t.accent, 1.08) : menu.t.accent)
                       : (bm.containsMouse && enabledState ? menu.t.hover : menu.t.input)
        border.color: primary ? menu.t.accent : menu.t.border
        Row {
            id: row
            anchors.centerIn: parent
            spacing: 5
            Ico { visible: btn.icon !== ""; name: btn.icon; width: 13; height: 13
                  anchors.verticalCenter: parent.verticalCenter
                  tint: btn.primary ? menu.t.accentFg : menu.t.fg }
            Text {
                visible: btn.label !== ""
                text: btn.label
                color: btn.primary ? menu.t.accentFg : menu.t.fg
                font.pixelSize: 12; font.weight: Font.DemiBold
                anchors.verticalCenter: parent.verticalCenter
            }
        }
        MouseArea {
            id: bm
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: btn.enabledState ? Qt.PointingHandCursor : Qt.ArrowCursor
            onClicked: if (btn.enabledState) btn.clicked()
        }
    }

    component Seg: Rectangle {
        id: seg
        property var options: []
        property int current: 0
        signal picked(int index)
        implicitWidth: segRow.implicitWidth + 4
        implicitHeight: 26
        radius: 8
        color: menu.t.input
        border.color: menu.t.border
        Row {
            id: segRow
            anchors.centerIn: parent
            spacing: 2
            Repeater {
                model: seg.options
                Rectangle {
                    required property var modelData
                    required property int index
                    objectName: "seg_" + modelData
                    width: Math.max(34, segText.implicitWidth + 16)
                    height: seg.height - 4
                    radius: 6
                    color: index === seg.current ? menu.t.accent
                                                 : (sm.containsMouse ? menu.t.hover : "transparent")
                    Text {
                        id: segText
                        anchors.centerIn: parent
                        text: parent.modelData
                        color: parent.index === seg.current ? menu.t.accentFg : menu.t.fg_dim
                        font.pixelSize: 11; font.weight: Font.Bold
                    }
                    MouseArea {
                        id: sm
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: { seg.current = parent.index; seg.picked(parent.index) }
                    }
                }
            }
        }
    }

    component Field: Rectangle {
        id: field
        property alias text: input.text
        property alias input: input
        property string placeholder: ""
        signal accepted()
        implicitHeight: 28
        radius: 8
        color: menu.t.input
        border.color: input.activeFocus ? menu.t.accent : menu.t.border
        TextInput {
            id: input
            anchors.fill: parent
            anchors.leftMargin: 9; anchors.rightMargin: 9
            verticalAlignment: TextInput.AlignVCenter
            color: menu.t.fg
            selectionColor: menu.t.accent
            selectedTextColor: menu.t.accentFg
            font.pixelSize: 12
            clip: true
            selectByMouse: true
            onAccepted: field.accepted()
            Text {
                anchors.fill: parent
                verticalAlignment: Text.AlignVCenter
                visible: !input.text && !input.activeFocus
                text: field.placeholder
                color: menu.t.fg_faint
                font.pixelSize: 12
                elide: Text.ElideRight
            }
        }
    }

    component Stepper: Rectangle {
        id: st
        property int value: 0
        property int from: 0
        property int to: 59
        property int step: 1
        function bump(d) {
            const span = to - from + 1
            value = from + (((value - from + d) % span) + span) % span
        }
        implicitWidth: 66
        implicitHeight: 40
        radius: 8
        color: menu.t.input
        border.color: menu.t.border
        Text {
            anchors.verticalCenter: parent.verticalCenter
            x: 10
            text: menu.pad2(st.value)
            color: menu.t.fg_bright
            font.pixelSize: 22; font.weight: Font.Bold
        }
        Column {
            anchors.right: parent.right; anchors.rightMargin: 4
            anchors.verticalCenter: parent.verticalCenter
            Repeater {
                model: ["up", "down"]
                Rectangle {
                    required property string modelData
                    width: 20; height: 17; radius: 5
                    color: am.containsMouse ? menu.t.hover : "transparent"
                    Ico { anchors.centerIn: parent; name: parent.modelData; width: 12; height: 12
                          tint: menu.t.fg_dim }
                    MouseArea {
                        id: am
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: st.bump(parent.modelData === "up" ? st.step : -st.step)
                    }
                }
            }
        }
        MouseArea {
            anchors.fill: parent
            anchors.rightMargin: 26
            acceptedButtons: Qt.NoButton
            onWheel: (wheel) => st.bump(wheel.angleDelta.y > 0 ? st.step : -st.step)
        }
    }

    component Toggle: Rectangle {
        id: tg
        property bool checked: false
        signal toggled(bool on)
        width: 34; height: 20; radius: 10
        color: checked ? menu.t.accent : menu.t.input
        border.color: checked ? menu.t.accent : menu.t.border
        Rectangle {
            width: 14; height: 14; radius: 7
            y: 3
            x: tg.checked ? tg.width - width - 3 : 3
            color: tg.checked ? menu.t.accentFg : menu.t.fg_dim
            Behavior on x { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
        }
        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: tg.toggled(!tg.checked)
        }
    }

    // ---- the menu -------------------------------------------------------
    Item {
        id: panel
        objectName: "clockMenuPanel"
        anchors.fill: parent
        anchors.margins: 6
        transformOrigin: Item.Top
        Keys.onEscapePressed: menu.close()
        focus: true

        Repeater {                 // soft shadow
            model: 3
            Rectangle {
                required property int index
                x: -index - 1; y: 1 + index; width: panel.width + 2 * (index + 1)
                height: panel.height + index + 1; radius: 14 + index
                color: "#000000"; opacity: menu.t.name === "white" ? 0.04 : 0.10
            }
        }

        Rectangle {
            id: bg
            anchors.fill: parent
            radius: 14
            color: menu.t.panel
            border.color: menu.t.border

            // ---- header: live time, date, 12h/24h ------------------------
            Item {
                id: header
                x: 14; y: 12
                width: parent.width - 28
                height: 50
                Row {
                    id: bigTime
                    spacing: 5
                    Text {
                        objectName: "menuTime"
                        text: {
                            const h = menu.now.getHours(), m = menu.pad2(menu.now.getMinutes()),
                                  s = menu.pad2(menu.now.getSeconds())
                            return (menu.h24 ? menu.pad2(h) : ((h % 12) || 12)) + ":" + m + ":" + s
                        }
                        color: menu.t.fg_bright
                        font.pixelSize: 26; font.weight: Font.Bold
                        font.features: { "tnum": 1 }
                    }
                    Text {
                        visible: !menu.h24
                        anchors.baseline: parent.children[0].baseline
                        text: menu.now.getHours() < 12 ? "AM" : "PM"
                        color: menu.t.fg_dim
                        font.pixelSize: 12; font.weight: Font.Bold
                    }
                }
                Text {
                    anchors.top: bigTime.bottom
                    text: Qt.formatDate(menu.now, "dddd, d MMMM yyyy")
                    color: menu.t.fg_dim
                    font.pixelSize: 12
                }
                Seg {
                    objectName: "formatSeg"
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    options: ["12h", "24h"]
                    current: menu.h24 ? 1 : 0
                    onPicked: (i) => clock.setUse24h(i === 1)
                }
            }

            // ---- tabs ----------------------------------------------------
            Rectangle {
                id: tabs
                x: 12; y: header.y + header.height + 8
                width: parent.width - 24
                height: 32
                radius: 9
                color: menu.t.editor
                border.color: menu.t.border_soft
                Row {
                    anchors.fill: parent
                    anchors.margins: 3
                    spacing: 3
                    Repeater {
                        model: [{ "key": "calendar", "label": "Calendar", "icon": "calendar" },
                                { "key": "alarms", "label": "Alarms", "icon": "bell" },
                                { "key": "stopwatch", "label": "Stopwatch", "icon": "stopwatch" }]
                        Rectangle {
                            required property var modelData
                            objectName: "tab_" + modelData.key
                            readonly property bool on: menu.tab === modelData.key
                            width: (tabs.width - 6 - 6) / 3
                            height: tabs.height - 6
                            radius: 7
                            color: on ? menu.t.hover : (tm.containsMouse ? menu.t.input : "transparent")
                            border.color: on ? menu.t.border : "transparent"
                            Row {
                                anchors.centerIn: parent
                                spacing: 6
                                Ico { name: parent.parent.modelData.icon; width: 14; height: 14
                                      anchors.verticalCenter: parent.verticalCenter
                                      tint: parent.parent.on ? menu.t.fg_bright : menu.t.fg_dim }
                                Text {
                                    text: parent.parent.modelData.label
                                    color: parent.parent.on ? menu.t.fg_bright : menu.t.fg_dim
                                    font.pixelSize: 12; font.weight: Font.DemiBold
                                    anchors.verticalCenter: parent.verticalCenter
                                }
                            }
                            MouseArea {
                                id: tm
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: menu.tab = parent.modelData.key
                            }
                        }
                    }
                }
            }

            Item {
                id: pages
                x: 12; y: tabs.y + tabs.height + 10
                width: parent.width - 24
                height: parent.height - y - 12

                // ================= Calendar + date logs =================
                Item {
                    id: calPage
                    objectName: "calendarPage"
                    anchors.fill: parent
                    visible: menu.tab === "calendar"

                    Item {
                        id: monthNav
                        width: parent.width; height: 26
                        Rectangle {
                            width: 26; height: 26; radius: 7
                            color: ml.containsMouse ? menu.t.hover : "transparent"
                            Ico { anchors.centerIn: parent; name: "left"; tint: menu.t.fg_dim }
                            MouseArea { id: ml; anchors.fill: parent; hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: menu.shiftMonth(-1) }
                        }
                        Text {
                            objectName: "monthTitle"
                            anchors.centerIn: parent
                            text: Qt.formatDate(new Date(menu.viewYear, menu.viewMonth, 1), "MMMM yyyy")
                            color: menu.t.fg_bright
                            font.pixelSize: 13; font.weight: Font.Bold
                        }
                        Row {
                            anchors.right: parent.right
                            spacing: 4
                            Btn { label: "Today"; height: 26
                                  onClicked: { const n = new Date(); menu.viewYear = n.getFullYear()
                                               menu.viewMonth = n.getMonth()
                                               menu.selected = new Date(n.getFullYear(), n.getMonth(), n.getDate()) } }
                            Rectangle {
                                width: 26; height: 26; radius: 7
                                color: mr.containsMouse ? menu.t.hover : "transparent"
                                Ico { anchors.centerIn: parent; name: "right"; tint: menu.t.fg_dim }
                                MouseArea { id: mr; anchors.fill: parent; hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: menu.shiftMonth(1) }
                            }
                        }
                    }

                    Row {
                        id: dowRow
                        y: monthNav.height + 6
                        Repeater {
                            model: 7
                            Text {
                                required property int index
                                width: pages.width / 7
                                horizontalAlignment: Text.AlignHCenter
                                text: Qt.locale().dayName((Qt.locale().firstDayOfWeek + index) % 7,
                                                          Locale.ShortFormat).substring(0, 2)
                                color: menu.t.fg_faint
                                font.pixelSize: 10; font.weight: Font.Bold
                            }
                        }
                    }

                    Grid {
                        id: grid
                        objectName: "calendarGrid"
                        y: dowRow.y + 16
                        columns: 7
                        Repeater {
                            model: 42
                            Item {
                                id: cell
                                required property int index
                                readonly property var date: new Date(menu.viewYear, menu.viewMonth,
                                                                     1 - menu.gridOffset + index)
                                readonly property bool inMonth: date.getMonth() === menu.viewMonth
                                readonly property bool isToday: menu.sameDay(date, menu.now)
                                readonly property bool isSel: menu.sameDay(date, menu.selected)
                                readonly property bool hasLog: inMonth
                                                               && menu.logDays.indexOf(date.getDate()) >= 0
                                objectName: "day_" + menu.iso(date)
                                width: pages.width / 7
                                height: 25
                                Rectangle {
                                    anchors.centerIn: parent
                                    width: 30; height: 23; radius: 7
                                    color: cell.isSel ? menu.t.accent
                                                      : (dm.containsMouse ? menu.t.hover : "transparent")
                                    border.color: cell.isToday && !cell.isSel ? menu.t.accent : "transparent"
                                    border.width: 1.5
                                    Text {
                                        anchors.centerIn: parent
                                        anchors.verticalCenterOffset: cell.hasLog ? -2 : 0
                                        text: cell.date.getDate()
                                        color: cell.isSel ? menu.t.accentFg
                                               : cell.inMonth ? menu.t.fg : menu.t.fg_faint
                                        opacity: cell.inMonth ? 1 : 0.55
                                        font.pixelSize: 12
                                        font.weight: cell.isToday ? Font.Bold : Font.Normal
                                    }
                                    Rectangle {
                                        visible: cell.hasLog
                                        width: 4; height: 4; radius: 2
                                        anchors.horizontalCenter: parent.horizontalCenter
                                        anchors.bottom: parent.bottom; anchors.bottomMargin: 2
                                        color: cell.isSel ? menu.t.accentFg : menu.t.accent
                                    }
                                    MouseArea {
                                        id: dm
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: {
                                            menu.selected = cell.date
                                            if (!cell.inMonth) { menu.viewYear = cell.date.getFullYear()
                                                                 menu.viewMonth = cell.date.getMonth() }
                                        }
                                    }
                                }
                            }
                        }
                    }

                    Rectangle {
                        id: sep
                        y: grid.y + grid.height + 6
                        width: parent.width; height: 1
                        color: menu.t.border_soft
                    }
                    Text {
                        id: logTitle
                        objectName: "logTitle"
                        y: sep.y + 8
                        text: "Logs · " + Qt.formatDate(menu.selected, "ddd d MMM")
                        color: menu.t.fg_bright
                        font.pixelSize: 12; font.weight: Font.Bold
                    }
                    Text {
                        anchors.right: parent.right
                        anchors.verticalCenter: logTitle.verticalCenter
                        text: menu.selectedLogs.length ? menu.selectedLogs.length
                                                         + (menu.selectedLogs.length === 1 ? " entry" : " entries")
                                                       : ""
                        color: menu.t.fg_faint
                        font.pixelSize: 11
                    }

                    ListView {
                        id: logList
                        objectName: "logList"
                        y: logTitle.y + 20
                        width: parent.width
                        height: addLogRow.y - y - 6
                        clip: true
                        spacing: 3
                        model: menu.selectedLogs
                        Text {
                            anchors.centerIn: parent
                            visible: logList.count === 0
                            text: "Nothing logged for this day"
                            color: menu.t.fg_faint
                            font.pixelSize: 11
                        }
                        delegate: Rectangle {
                            required property var modelData
                            width: logList.width
                            height: 26
                            radius: 7
                            color: lm.containsMouse ? menu.t.hover : menu.t.editor
                            Row {
                                x: 8
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 7
                                Text {
                                    visible: modelData.task === true
                                    text: modelData.done ? "☑" : "☐"
                                    color: modelData.done ? menu.t.fg_faint
                                                          : menu.t.accent
                                    font.pixelSize: 13
                                    anchors.verticalCenter: parent.verticalCenter
                                }
                                Rectangle {
                                    visible: parent.parent.modelData.time !== ""
                                    width: tTxt.implicitWidth + 12; height: 18; radius: 5
                                    color: menu.t.input
                                    border.color: menu.t.border
                                    anchors.verticalCenter: parent.verticalCenter
                                    Text { id: tTxt; anchors.centerIn: parent
                                           text: parent.parent.parent.modelData.time
                                           color: menu.t.accent; font.pixelSize: 10; font.weight: Font.Bold }
                                }
                                Text {
                                    width: logList.width - 110
                                    text: parent.parent.modelData.text
                                    color: modelData.done ? menu.t.fg_faint : menu.t.fg
                                    font.pixelSize: 12
                                    font.strikeout: modelData.done === true
                                    elide: Text.ElideRight
                                    anchors.verticalCenter: parent.verticalCenter
                                }
                            }
                            MouseArea { id: lm; anchors.fill: parent; hoverEnabled: true
                                        acceptedButtons: Qt.NoButton }
                            Rectangle {
                                anchors.right: parent.right; anchors.rightMargin: 4
                                anchors.verticalCenter: parent.verticalCenter
                                width: 20; height: 20; radius: 6
                                visible: modelData.task !== true
                                         && (lm.containsMouse || xm.containsMouse)
                                color: xm.containsMouse ? menu.t.hover : "transparent"
                                Ico { anchors.centerIn: parent; name: "close"; width: 11; height: 11
                                      tint: menu.t.danger }
                                MouseArea { id: xm; anchors.fill: parent; hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: clock.removeLog(parent.parent.modelData.id) }
                            }
                        }
                    }

                    Text {
                        id: logErr
                        objectName: "logError"
                        anchors.bottom: addLogRow.top; anchors.bottomMargin: 2
                        visible: menu.logError !== ""
                        text: menu.logError
                        color: menu.t.danger
                        font.pixelSize: 10
                    }
                    Row {
                        id: addLogRow
                        anchors.bottom: parent.bottom
                        width: parent.width
                        spacing: 5
                        Field {
                            id: logTime
                            objectName: "logTimeField"
                            width: 62
                            placeholder: "Time"
                            onAccepted: logText.input.forceActiveFocus()
                        }
                        Seg {
                            id: logMer
                            objectName: "logMeridiem"
                            visible: !menu.h24
                            options: ["AM", "PM"]
                            current: menu.now.getHours() < 12 ? 0 : 1
                            anchors.verticalCenter: parent.verticalCenter
                        }
                        Field {
                            id: logText
                            objectName: "logTextField"
                            width: parent.width - logTime.width - (logMer.visible ? logMer.width + 5 : 0)
                                   - addLogBtn.width - 15
                            placeholder: "Log or schedule something…"
                            onAccepted: menu.submitLog()
                        }
                        Btn {
                            id: addLogBtn
                            objectName: "addLogButton"
                            icon: "plus"; primary: true; width: 32
                            onClicked: menu.submitLog()
                        }
                    }
                }

                // ================= Alarms =================
                Item {
                    id: alarmPage
                    objectName: "alarmsPage"
                    anchors.fill: parent
                    visible: menu.tab === "alarms"

                    Rectangle {
                        id: alarmBox
                        width: parent.width
                        height: 108
                        radius: 10
                        color: menu.t.editor
                        border.color: menu.t.border_soft
                        Row {
                            id: pickRow
                            x: 10; y: 10
                            spacing: 6
                            Stepper {
                                id: hourStep
                                objectName: "alarmHour"
                                from: menu.h24 ? 0 : 1
                                to: menu.h24 ? 23 : 12
                                value: 7
                            }
                            Text { text: ":"; color: menu.t.fg_dim; font.pixelSize: 22
                                   font.weight: Font.Bold; anchors.verticalCenter: parent.verticalCenter }
                            Stepper { id: minStep; objectName: "alarmMinute"; from: 0; to: 59; value: 0 }
                            Seg {
                                id: alarmMer
                                objectName: "alarmMeridiem"
                                visible: !menu.h24
                                options: ["AM", "PM"]
                                current: 0
                                anchors.verticalCenter: parent.verticalCenter
                            }
                        }
                        Row {
                            x: 10
                            anchors.bottom: parent.bottom; anchors.bottomMargin: 10
                            spacing: 6
                            Field {
                                id: alarmLabel
                                objectName: "alarmLabelField"
                                width: alarmBox.width - 20 - repeatSeg.width - addAlarmBtn.width - 12
                                placeholder: "Label (optional)"
                                onAccepted: menu.submitAlarm()
                            }
                            Seg { id: repeatSeg; objectName: "alarmRepeat"
                                  options: ["Once", "Daily"]; current: 0
                                  anchors.verticalCenter: parent.verticalCenter }
                            Btn { id: addAlarmBtn; objectName: "addAlarmButton"
                                  label: "Add"; icon: "plus"; primary: true
                                  onClicked: menu.submitAlarm() }
                        }
                    }
                    Text {
                        y: alarmBox.height + 4
                        visible: menu.alarmError !== ""
                        text: menu.alarmError
                        color: menu.t.danger
                        font.pixelSize: 10
                    }

                    ListView {
                        id: alarmList
                        objectName: "alarmList"
                        y: alarmBox.height + 18
                        width: parent.width
                        height: parent.height - y
                        clip: true
                        spacing: 4
                        model: clock.alarms
                        Column {
                            anchors.centerIn: parent
                            visible: alarmList.count === 0
                            spacing: 6
                            Ico { anchors.horizontalCenter: parent.horizontalCenter
                                  name: "bell"; width: 22; height: 22; tint: menu.t.fg_faint }
                            Text { text: "No alarms yet"; color: menu.t.fg_faint; font.pixelSize: 11 }
                        }
                        delegate: Rectangle {
                            required property var modelData
                            width: alarmList.width
                            height: 46
                            radius: 9
                            color: menu.t.editor
                            border.color: menu.t.border_soft
                            opacity: modelData.enabled ? 1 : 0.6
                            Column {
                                x: 12
                                anchors.verticalCenter: parent.verticalCenter
                                Text {
                                    text: parent.parent.modelData.time
                                    color: menu.t.fg_bright
                                    font.pixelSize: 18; font.weight: Font.Bold
                                }
                                Text {
                                    width: alarmList.width - 120
                                    text: (parent.parent.modelData.label || "Alarm") + "  ·  "
                                          + (parent.parent.modelData.daily ? "Daily" : "Once")
                                    color: menu.t.fg_dim
                                    font.pixelSize: 11
                                    elide: Text.ElideRight
                                }
                            }
                            Row {
                                anchors.right: parent.right; anchors.rightMargin: 8
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 6
                                Toggle {
                                    checked: parent.parent.modelData.enabled
                                    anchors.verticalCenter: parent.verticalCenter
                                    onToggled: (on) => clock.setAlarmEnabled(parent.parent.modelData.id, on)
                                }
                                Rectangle {
                                    width: 24; height: 24; radius: 7
                                    color: dx.containsMouse ? menu.t.hover : "transparent"
                                    Ico { anchors.centerIn: parent; name: "close"; width: 12; height: 12
                                          tint: menu.t.danger }
                                    MouseArea { id: dx; anchors.fill: parent; hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: clock.removeAlarm(parent.parent.parent.modelData.id) }
                                }
                            }
                        }
                    }
                }

                // ================= Stopwatch =================
                Item {
                    id: swPage
                    objectName: "stopwatchPage"
                    anchors.fill: parent
                    visible: menu.tab === "stopwatch"

                    property real elapsed: clock.swElapsedMs()
                    Timer {
                        interval: 31; repeat: true
                        running: swPage.visible && menu.visible && clock.swRunning
                        onTriggered: swPage.elapsed = clock.swElapsedMs()
                    }
                    Connections {
                        target: clock
                        function onStopwatchChanged() { swPage.elapsed = clock.swElapsedMs() }
                    }

                    Rectangle {
                        id: readout
                        width: parent.width; height: 92
                        radius: 12
                        color: menu.t.editor
                        border.color: clock.swRunning ? menu.t.accent : menu.t.border_soft
                        Text {
                            objectName: "stopwatchReadout"
                            anchors.centerIn: parent
                            text: menu.fmtStopwatch(swPage.elapsed)
                            color: menu.t.fg_bright
                            font.pixelSize: 40; font.weight: Font.Bold
                            font.features: { "tnum": 1 }
                        }
                    }
                    Row {
                        id: swButtons
                        y: readout.height + 10
                        anchors.horizontalCenter: parent.horizontalCenter
                        spacing: 8
                        Btn { objectName: "swStart"; width: 104; height: 32; primary: true
                              label: clock.swRunning ? "Pause" : (swPage.elapsed > 0 ? "Resume" : "Start")
                              onClicked: clock.swToggle() }
                        Btn { objectName: "swLap"; width: 80; height: 32; label: "Lap"
                              enabledState: clock.swRunning; onClicked: clock.swLap() }
                        Btn { objectName: "swReset"; width: 80; height: 32; label: "Reset"
                              enabledState: swPage.elapsed > 0; onClicked: clock.swReset() }
                    }
                    ListView {
                        id: lapList
                        objectName: "lapList"
                        y: swButtons.y + 44
                        width: parent.width
                        height: parent.height - y
                        clip: true
                        model: clock.swLaps
                        Text {
                            anchors.centerIn: parent
                            visible: lapList.count === 0
                            text: "Laps show up here"
                            color: menu.t.fg_faint
                            font.pixelSize: 11
                        }
                        delegate: Item {
                            required property var modelData
                            width: lapList.width
                            height: 26
                            Text { x: 6; anchors.verticalCenter: parent.verticalCenter
                                   text: "Lap " + parent.modelData.n
                                   color: menu.t.fg_dim; font.pixelSize: 12 }
                            Text { anchors.centerIn: parent
                                   text: "+" + menu.fmtStopwatch(parent.modelData.split)
                                   color: menu.t.fg_faint; font.pixelSize: 12
                                   font.features: { "tnum": 1 } }
                            Text { anchors.right: parent.right; anchors.rightMargin: 6
                                   anchors.verticalCenter: parent.verticalCenter
                                   text: menu.fmtStopwatch(parent.modelData.total)
                                   color: menu.t.fg; font.pixelSize: 12; font.weight: Font.DemiBold
                                   font.features: { "tnum": 1 } }
                            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1
                                        color: menu.t.border_soft }
                        }
                    }
                }
            }
        }
    }

    // ---- calendar state & actions ---------------------------------------
    property int viewYear: now.getFullYear()
    property int viewMonth: now.getMonth()
    property var selected: new Date()
    readonly property int gridOffset: (new Date(viewYear, viewMonth, 1).getDay()
                                       - Qt.locale().firstDayOfWeek + 7) % 7
    readonly property var logDays: { clock.revision; return clock.logDays(viewYear, viewMonth + 1) }
    readonly property var selectedLogs: { clock.revision; clock.use24h; return clock.logsFor(iso(selected)) }
    property string logError: ""
    property string alarmError: ""

    function shiftMonth(d) {
        const m = new Date(viewYear, viewMonth + d, 1)
        viewYear = m.getFullYear(); viewMonth = m.getMonth()
    }
    function submitLog() {
        logError = clock.addLog(iso(selected), logTime.text, logMer.current === 0 ? "AM" : "PM",
                                logText.text)
        if (logError === "") { logTime.text = ""; logText.text = "" }
    }
    function submitAlarm() {
        let h = hourStep.value
        if (!h24) h = h % 12 + (alarmMer.current === 1 ? 12 : 0)
        alarmError = clock.addAlarm(h, minStep.value, alarmLabel.text, repeatSeg.current === 1)
        if (alarmError === "") alarmLabel.text = ""
    }
    function fmtStopwatch(ms) {
        const cs = Math.floor(ms / 10) % 100, s = Math.floor(ms / 1000) % 60,
              m = Math.floor(ms / 60000) % 60, h = Math.floor(ms / 3600000)
        return (h > 0 ? h + ":" + pad2(m) : pad2(m)) + ":" + pad2(s) + "." + pad2(cs)
    }
    // switching 12h <-> 24h keeps the alarm picker on the same time of day
    onH24Changed: {
        if (h24) {
            hourStep.value = (hourStep.value % 12) + (alarmMer.current === 1 ? 12 : 0)
        } else {
            const v = hourStep.value
            alarmMer.current = v >= 12 ? 1 : 0
            hourStep.value = (v % 12) || 12
        }
    }
}
