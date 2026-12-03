import QtQuick
import QtQuick.Controls.Basic

// History, sliding in from the right: search, grouped by day, open, remove,
// clear everything (asks once more first).
Item {
    id: drawer
    property bool shown: false
    property var items: []
    property bool confirmClear: false
    function open() { shown = true; refresh(); search.text = ""; search.forceActiveFocus() }
    function close() { shown = false; confirmClear = false }
    function toggle() { if (shown) close(); else open() }
    function refresh() { items = backend.historyItems(search.text) }

    visible: shown || slide.x < width
    Connections { target: backend; function onHistoryChanged() { if (drawer.shown) drawer.refresh() } }

    // dim the page; click outside to close
    Rectangle {
        anchors.fill: parent
        color: Qt.rgba(0, 0, 0, drawer.shown ? 0.18 : 0)
        Behavior on color { ColorAnimation { duration: 200 } }
        TapHandler { onTapped: drawer.close() }
    }

    Rectangle {
        id: slide
        objectName: "historyPanel"
        width: Math.min(400, drawer.width - 40)
        height: drawer.height
        x: drawer.shown ? drawer.width - width : drawer.width
        Behavior on x { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } }
        color: theme.editor
        border.color: theme.border
        Rectangle { anchors { left: parent.left; top: parent.top; bottom: parent.bottom } width: 1; color: theme.border }
        TapHandler {}       // swallow clicks so the backdrop doesn't close it

        Text {
            id: heading
            anchors { left: parent.left; top: parent.top; leftMargin: 18; topMargin: 16 }
            text: "History"
            color: theme.fg
            font.pixelSize: 16
            font.bold: true
        }
        Rectangle {
            anchors { right: parent.right; rightMargin: 12; verticalCenter: heading.verticalCenter }
            width: 28; height: 28; radius: 14
            color: xHover.hovered ? theme.hover : "transparent"
            Icon { anchors.centerIn: parent; name: "x"; size: 13; color: theme.fg_dim }
            HoverHandler { id: xHover }
            TapHandler { onTapped: drawer.close() }
        }

        Rectangle {
            id: searchBox
            anchors { left: parent.left; right: parent.right; top: heading.bottom; margins: 14; topMargin: 12 }
            height: 34; radius: 17
            color: theme.input
            border.color: search.activeFocus ? theme.accent : theme.border
            Icon { id: sIcon; anchors { left: parent.left; leftMargin: 12; verticalCenter: parent.verticalCenter } name: "search"; size: 14; color: theme.fg_faint }
            TextInput {
                id: search
                objectName: "historySearch"
                anchors { left: sIcon.right; leftMargin: 8; right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
                color: theme.fg
                font.pixelSize: 13
                clip: true
                onTextChanged: drawer.refresh()
                Keys.onEscapePressed: drawer.close()
                Text { anchors.fill: parent; verticalAlignment: Text.AlignVCenter; visible: !search.text.length; text: "Search history"; color: theme.fg_faint; font.pixelSize: 13 }
            }
        }

        ListView {
            id: list
            objectName: "historyList"
            anchors { left: parent.left; right: parent.right; top: searchBox.bottom; bottom: footer.top; topMargin: 8 }
            clip: true
            model: drawer.items
            boundsBehavior: Flickable.StopAtBounds
            ScrollIndicator.vertical: ScrollIndicator {}
            section.property: "day"
            section.delegate: Text {
                required property string section
                leftPadding: 18; topPadding: 12; bottomPadding: 4
                text: section
                color: theme.fg_dim
                font.pixelSize: 11
                font.bold: true
            }
            delegate: Rectangle {
                id: row
                required property var modelData
                width: list.width
                height: 50
                color: rowHover.hovered ? theme.hover : "transparent"
                Behavior on color { ColorAnimation { duration: 100 } }
                Rectangle {
                    id: badge
                    anchors { left: parent.left; leftMargin: 16; verticalCenter: parent.verticalCenter }
                    width: 26; height: 26; radius: 13
                    color: Qt.hsla(((row.modelData.letter || "?").charCodeAt(0) * 37 % 360) / 360, 0.45, 0.55, 0.9)
                    Text { anchors.centerIn: parent; text: row.modelData.letter || "?"; color: "#ffffff"; font.pixelSize: 12; font.bold: true }
                }
                Column {
                    anchors { left: badge.right; leftMargin: 12; right: removeBtn.left; rightMargin: 6; verticalCenter: parent.verticalCenter }
                    spacing: 2
                    Text { width: parent.width; text: row.modelData.label; color: theme.fg; font.pixelSize: 13; elide: Text.ElideRight }
                    Text { width: parent.width; text: row.modelData.host + "  \u00b7  " + row.modelData.time; color: theme.fg_faint; font.pixelSize: 11; elide: Text.ElideRight }
                }
                Rectangle {
                    id: removeBtn
                    anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
                    width: 26; height: 26; radius: 13
                    opacity: rowHover.hovered ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 100 } }
                    color: rmHover.hovered ? theme.border : "transparent"
                    Icon { anchors.centerIn: parent; name: "x"; size: 11; color: theme.fg_dim }
                    HoverHandler { id: rmHover }
                    TapHandler { onTapped: backend.removeHistory(row.modelData.url) }
                }
                HoverHandler { id: rowHover; cursorShape: Qt.PointingHandCursor }
                TapHandler {
                    onTapped: { backend.load(backend.currentTabId, row.modelData.url); drawer.close() }
                }
            }
        }
        Text {
            anchors.centerIn: list
            visible: drawer.items.length === 0
            text: search.text.length ? "Nothing in your history matches." : "No history yet."
            color: theme.fg_faint
            font.pixelSize: 12
        }

        Rectangle {
            id: footer
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            height: 54
            color: theme.editor
            Rectangle { anchors { left: parent.left; right: parent.right; top: parent.top } height: 1; color: theme.border_soft }
            Rectangle {
                objectName: "clearHistory"
                anchors.centerIn: parent
                width: clearText.implicitWidth + 30; height: 32; radius: 16
                color: drawer.confirmClear ? theme.danger : (clearHover.hovered ? theme.hover : "transparent")
                border.color: drawer.confirmClear ? theme.danger : theme.border
                Behavior on color { ColorAnimation { duration: 140 } }
                Row {
                    id: clearText
                    anchors.centerIn: parent
                    spacing: 7
                    Icon { anchors.verticalCenter: parent.verticalCenter; name: "trash"; size: 13; color: drawer.confirmClear ? theme.editor : theme.fg_dim }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        text: drawer.confirmClear ? "Click again to clear everything" : "Clear browsing history"
                        color: drawer.confirmClear ? theme.editor : theme.fg_dim
                        font.pixelSize: 12
                        font.bold: drawer.confirmClear
                    }
                }
                HoverHandler { id: clearHover; cursorShape: Qt.PointingHandCursor }
                TapHandler {
                    onTapped: {
                        if (drawer.confirmClear) { backend.clearHistory(); drawer.confirmClear = false }
                        else { drawer.confirmClear = true; confirmTimer.restart() }
                    }
                }
                Timer { id: confirmTimer; interval: 3500; onTriggered: drawer.confirmClear = false }
            }
        }
    }
}
