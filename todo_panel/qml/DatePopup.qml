import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Due-date picker: quick picks, type-it ("fri 5pm"), a month calendar and
// a time row. Emits picked(date "YYYY-MM-DD" or "", time "HH:MM" or "").
Popup {
    id: pop
    property string date: ""
    property string time: ""
    property int viewYear: 2026
    property int viewMonth: 1
    property var cells: []
    property string typedError: ""
    signal picked(string date, string time)

    objectName: "datePopup"
    width: 300
    padding: 14
    modal: false
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside

    function openFor(item, curDate, curTime) {
        date = curDate || ""
        time = curTime || ""
        var base = date.length ? date : backend.todayIso()
        viewYear = parseInt(base.substr(0, 4))
        viewMonth = parseInt(base.substr(5, 2))
        refreshGrid()
        typed.text = ""
        typedError = ""
        timeField.text = time.length ? backend.fmtTime(time) : ""
        var p = item.mapToItem(pop.parent, 0, item.height + 6)
        x = Math.max(6, Math.min(p.x, pop.parent.width - width - 6))
        var below = p.y
        y = (below + 440 > pop.parent.height) ? Math.max(6, p.y - item.height - 12 - 440) : below
        open()
    }
    function refreshGrid() { cells = backend.monthGrid(viewYear, viewMonth) }
    function shiftMonth(n) {
        var m = viewMonth + n, yv = viewYear
        while (m < 1) { m += 12; yv -= 1 }
        while (m > 12) { m -= 12; yv += 1 }
        viewMonth = m; viewYear = yv
        refreshGrid()
    }
    function finish(d, t) { picked(d, d.length ? t : ""); close() }
    function applyTyped() {
        var r = backend.parseDue(typed.text)
        if (!r.ok) { typedError = r.error; return }
        if (!r.date.length) return
        finish(r.date, r.time.length ? r.time : time)
    }
    function readTime() {
        var t = timeField.text.trim()
        if (!t.length) return ""
        var r = backend.parseDue("today " + t)
        return r.ok ? r.time : null
    }

    enter: Transition {
        ParallelAnimation {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 140; easing.type: Easing.OutCubic }
            NumberAnimation { property: "scale"; from: 0.96; to: 1; duration: 160; easing.type: Easing.OutCubic }
        }
    }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 100 } }
    background: Rectangle { radius: 12; color: theme.panel; border.color: theme.border }

    contentItem: Column {
        spacing: 10

        // quick picks
        Flow {
            width: parent.width
            spacing: 6
            Repeater {
                model: [["Today", 0], ["Tomorrow", 1], ["Next week", 7], ["No date", -1]]
                delegate: Chip {
                    required property var modelData
                    label: modelData[0]
                    iconName: modelData[1] === -1 ? "x" : (modelData[1] === 0 ? "sun" : "calendar")
                    onClicked: {
                        if (modelData[1] === -1) pop.finish("", "")
                        else if (modelData[1] === 7) pop.finish(backend.nextWeekIso(), pop.time)
                        else pop.finish(backend.shiftDate("", modelData[1]), pop.time)
                    }
                }
            }
        }

        // type it
        TextField {
            id: typed
            objectName: "dateTyped"
            width: parent.width
            placeholderText: "Type a date \u2014 \u201cfri 5pm\u201d, \u201cin 3 days\u201d"
            placeholderTextColor: theme.fg_faint
            color: theme.fg
            font.pixelSize: 13
            selectByMouse: true
            background: Rectangle {
                radius: 8; color: theme.input
                border.color: pop.typedError.length ? theme.danger : typed.activeFocus ? theme.accent : theme.border
            }
            onTextChanged: pop.typedError = ""
            Keys.onReturnPressed: pop.applyTyped()
            Keys.onEnterPressed: pop.applyTyped()
        }
        Text {
            visible: typed.text.length > 0
            width: parent.width
            wrapMode: Text.WordWrap
            font.pixelSize: 12
            property var preview: backend.parseDue(typed.text)
            color: pop.typedError.length || !preview.ok ? theme.danger : theme.fg_dim
            text: pop.typedError.length ? pop.typedError
                : preview.ok ? ("\u21b5  " + preview.label) : preview.error
        }

        // month header
        RowLayout {
            width: parent.width
            IconButton { iconName: "left"; iconSize: 14; implicitWidth: 26; implicitHeight: 26; onClicked: pop.shiftMonth(-1) }
            Text {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                text: backend.monthTitle(pop.viewYear, pop.viewMonth)
                color: theme.fg
                font.pixelSize: 13
                font.bold: true
            }
            IconButton { iconName: "right"; iconSize: 14; implicitWidth: 26; implicitHeight: 26; onClicked: pop.shiftMonth(1) }
        }

        // weekday initials + day grid
        Grid {
            id: grid
            columns: 7
            spacing: 2
            readonly property real cell: (parent.width - 12) / 7
            Repeater {
                model: ["M", "T", "W", "T", "F", "S", "S"]
                delegate: Text {
                    required property string modelData
                    width: grid.cell; height: 18
                    horizontalAlignment: Text.AlignHCenter
                    text: modelData
                    color: theme.fg_faint
                    font.pixelSize: 11
                    font.bold: true
                }
            }
            Repeater {
                model: pop.cells
                delegate: Rectangle {
                    id: day
                    required property var modelData
                    readonly property bool chosen: modelData.iso === pop.date
                    width: grid.cell; height: grid.cell * 0.82
                    radius: 7
                    color: chosen ? theme.accent : dh.hovered ? theme.hover : "transparent"
                    border.width: modelData.today && !chosen ? 1 : 0
                    border.color: theme.accent
                    Behavior on color { ColorAnimation { duration: 100 } }
                    Text {
                        anchors.centerIn: parent
                        anchors.verticalCenterOffset: -1
                        text: day.modelData.day
                        font.pixelSize: 12
                        font.bold: day.modelData.today || day.chosen
                        color: day.chosen ? theme.editor
                             : !day.modelData.inMonth ? theme.fg_faint
                             : day.modelData.past ? theme.fg_dim : theme.fg
                        opacity: day.modelData.inMonth ? 1 : 0.6
                    }
                    Row {
                        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 3 }
                        spacing: 2
                        Repeater {
                            model: day.modelData.dots
                            delegate: Rectangle {
                                width: 3; height: 3; radius: 1.5
                                color: day.chosen ? theme.editor : theme.accent
                            }
                        }
                    }
                    HoverHandler { id: dh; cursorShape: Qt.PointingHandCursor }
                    TapHandler {
                        onTapped: {
                            var t = pop.readTime()
                            pop.finish(day.modelData.iso, t === null ? pop.time : t)
                        }
                    }
                }
            }
        }

        // time
        Rectangle { width: parent.width; height: 1; color: theme.border_soft }
        RowLayout {
            width: parent.width
            spacing: 8
            Icon { name: "clock"; size: 15; color: theme.fg_dim }
            TextField {
                id: timeField
                objectName: "timeField"
                Layout.fillWidth: true
                placeholderText: "Add a time (5:30 pm)"
                placeholderTextColor: theme.fg_faint
                color: pop.readTime() === null ? theme.danger : theme.fg
                font.pixelSize: 13
                selectByMouse: true
                background: Rectangle {
                    radius: 8; color: theme.input
                    border.color: timeField.activeFocus ? theme.accent : theme.border
                }
                Keys.onReturnPressed: {
                    var t = pop.readTime()
                    if (t === null) return
                    pop.finish(pop.date.length ? pop.date : backend.todayIso(), t)
                }
            }
        }
        Flow {
            width: parent.width
            spacing: 6
            Repeater {
                model: ["09:00", "12:00", "15:00", "18:00", "20:00"]
                delegate: Chip {
                    required property string modelData
                    label: backend.fmtTime(modelData)
                    set: pop.time === modelData
                    tint: theme.accent
                    onClicked: pop.finish(pop.date.length ? pop.date : backend.todayIso(), modelData)
                }
            }
            Chip {
                visible: pop.time.length > 0
                label: "No time"
                iconName: "x"
                onClicked: pop.finish(pop.date, "")
            }
        }
    }
}
