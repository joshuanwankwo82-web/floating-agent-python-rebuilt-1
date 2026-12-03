import QtQuick
import QtQuick.Controls.Basic

// The address bar: shows the page (or, on a results page, the search) and
// takes a URL or a search. Suggestions -- open/search first, then history --
// drop down while typing; arrows pick, Enter goes, Esc puts the page back.
Rectangle {
    id: bar
    property string pageUrl: backend.currentTab.url || ""
    readonly property bool secure: pageUrl.indexOf("https://") === 0
    readonly property bool editing: input.activeFocus
    property var suggestions: []
    property int pick: 0
    signal submitted()

    implicitHeight: 34
    radius: 17
    color: editing ? theme.input : theme.panel
    border.width: 1
    border.color: editing ? theme.accent : (hover.hovered ? theme.border : theme.border_soft)
    Behavior on border.color { ColorAnimation { duration: 140 } }
    Behavior on color { ColorAnimation { duration: 140 } }

    function showPage() {
        if (!input.activeFocus) input.text = pageUrl.length ? backend.displayUrl(pageUrl) : ""
    }
    function focusAndSelect() {
        input.forceActiveFocus()
        input.selectAll()
    }
    function go(url) {
        popup.close()
        if (url && url.length) backend.load(backend.currentTabId, url)
        else backend.navigate(input.text)
        win.focusPage()
        bar.submitted()
    }
    onPageUrlChanged: showPage()
    Connections {
        target: backend
        function onCurrentChanged() { input.focus = false; bar.showPage() }
    }
    Component.onCompleted: showPage()

    HoverHandler { id: hover; cursorShape: Qt.IBeamCursor }

    Icon {
        id: lead
        anchors { left: parent.left; leftMargin: 12; verticalCenter: parent.verticalCenter }
        name: bar.editing || !bar.pageUrl.length ? "search" : (bar.secure ? "lock" : "unlock")
        size: 14
        color: !bar.editing && bar.pageUrl.length && !bar.secure ? theme.warn : theme.fg_faint
    }

    TextInput {
        id: input
        objectName: "addressInput"
        anchors { left: lead.right; leftMargin: 9; right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter }
        color: theme.fg
        selectionColor: Qt.rgba(0.45, 0.6, 0.95, 0.45)
        selectedTextColor: theme.fg_bright
        font.pixelSize: 13
        clip: true
        selectByMouse: true
        onActiveFocusChanged: {
            if (activeFocus) {
                if (bar.pageUrl.length) text = bar.pageUrl
                Qt.callLater(selectAll)
            } else {
                popup.close()
                bar.showPage()
            }
        }
        onTextEdited: {
            bar.suggestions = backend.suggest(text)
            bar.pick = 0
            if (bar.suggestions.length) popup.open(); else popup.close()
        }
        Keys.onDownPressed: if (popup.opened) bar.pick = Math.min(bar.pick + 1, bar.suggestions.length - 1)
        Keys.onUpPressed: if (popup.opened) bar.pick = Math.max(bar.pick - 1, 0)
        Keys.onEscapePressed: {
            if (popup.opened) popup.close()
            else { focus = false; win.focusPage() }
            text = bar.pageUrl.length ? bar.pageUrl : ""
            selectAll()
        }
        onAccepted: {
            if (!text.trim().length) return
            if (popup.opened && bar.suggestions.length) bar.go(bar.suggestions[bar.pick].url)
            else bar.go("")
        }

        Text {
            anchors.fill: parent
            verticalAlignment: Text.AlignVCenter
            visible: !input.text.length
            text: "Search " + backend.searchEngine + " or type an address"
            color: theme.fg_faint
            font.pixelSize: 13
            elide: Text.ElideRight
        }
    }

    Popup {
        id: popup
        objectName: "suggestions"
        y: bar.height + 6
        x: 0
        width: bar.width
        padding: 6
        closePolicy: Popup.CloseOnPressOutsideParent
        enter: Transition {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 120 }
            NumberAnimation { property: "y"; from: bar.height; to: bar.height + 6; duration: 140; easing.type: Easing.OutCubic }
        }
        background: Rectangle {
            radius: 12
            color: theme.editor
            border.color: theme.border
            Rectangle { z: -1; anchors.fill: parent; anchors.margins: -3; radius: 15; color: Qt.rgba(0, 0, 0, 0.18) }
        }
        contentItem: Column {
            spacing: 2
            Repeater {
                model: bar.suggestions
                delegate: Rectangle {
                    required property var modelData
                    required property int index
                    width: popup.width - 12
                    height: 34
                    radius: 8
                    color: index === bar.pick ? theme.hover : "transparent"
                    Icon {
                        id: kindIcon
                        anchors { left: parent.left; leftMargin: 10; verticalCenter: parent.verticalCenter }
                        name: modelData.kind === "history" ? "clock" : (modelData.kind === "search" ? "search" : "globe")
                        size: 14
                        color: theme.fg_faint
                    }
                    Text {
                        id: main
                        anchors { left: kindIcon.right; leftMargin: 10; verticalCenter: parent.verticalCenter }
                        width: Math.min(implicitWidth, parent.width - 70 - detail.implicitWidth)
                        text: modelData.label
                        color: theme.fg
                        font.pixelSize: 13
                        elide: Text.ElideRight
                    }
                    Text {
                        id: detail
                        anchors { left: main.right; leftMargin: 8; verticalCenter: parent.verticalCenter }
                        text: "\u2014 " + modelData.detail
                        color: theme.fg_faint
                        font.pixelSize: 12
                    }
                    HoverHandler { onHoveredChanged: if (hovered) bar.pick = index }
                    TapHandler { onTapped: bar.go(modelData.url) }
                }
            }
        }
    }
}
