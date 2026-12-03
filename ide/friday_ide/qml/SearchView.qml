import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// SEARCH: find (and replace) across the workspace or a folder.
Item {
    id: sv
    property bool showReplace: false
    property bool optCase: false
    property bool optWhole: false
    property bool optRegex: false
    function run() { ide.call("search_workspace", [query.text, optCase, optRegex, optWhole]) }
    Connections {
        target: ide
        function onEditorCommand(name, args) { if (name === "focusSearch") { query.forceActiveFocus(); query.selectAll() } }
    }
    Timer { id: debounce; interval: 280; onTriggered: sv.run() }
    component Toggle: Rectangle {
        property string label
        property bool on
        signal toggled()
        width: 24; height: 22; radius: 6
        color: on ? ide.colors.list_sel : (th.hovered ? ide.colors.hover : "transparent")
        border.color: on ? ide.colors.accent : "transparent"
        Text { anchors.centerIn: parent; text: parent.label; color: ide.colors.fg_dim; font.pixelSize: 11; font.bold: true }
        HoverHandler { id: th }
        TapHandler { onTapped: parent.toggled() }
    }
    ColumnLayout {
        anchors.fill: parent
        spacing: 6
        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 6
            Layout.rightMargin: 10
            spacing: 2
            IconButton { icon: sv.showReplace ? "chevron-down" : "chevron-right"; width: 20; height: 24; iconSize: 12; onClicked: sv.showReplace = !sv.showReplace }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                TextField {
                    id: query
                    objectName: "searchField"
                    Layout.fillWidth: true
                    implicitHeight: 26
                    placeholderText: "Search"
                    placeholderTextColor: ide.colors.fg_faint
                    color: ide.colors.fg
                    font.pixelSize: 12
                    rightPadding: 82
                    background: Rectangle { radius: 10; color: ide.colors.input; border.color: query.activeFocus ? ide.colors.accent : ide.colors.border_soft }
                    onTextEdited: debounce.restart()
                    onAccepted: sv.run()
                    Row {
                        anchors.right: parent.right
                        anchors.rightMargin: 3
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 2
                        Toggle { label: "Aa"; on: sv.optCase; onToggled: { sv.optCase = !sv.optCase; sv.run() } }
                        Toggle { label: "ab"; on: sv.optWhole; onToggled: { sv.optWhole = !sv.optWhole; sv.run() } }
                        Toggle { label: ".*"; on: sv.optRegex; onToggled: { sv.optRegex = !sv.optRegex; sv.run() } }
                    }
                }
                RowLayout {
                    visible: sv.showReplace
                    Layout.fillWidth: true
                    spacing: 4
                    TextField {
                        id: repl
                        Layout.fillWidth: true
                        implicitHeight: 26
                        placeholderText: "Replace"
                        placeholderTextColor: ide.colors.fg_faint
                        color: ide.colors.fg
                        font.pixelSize: 12
                        background: Rectangle { radius: 10; color: ide.colors.input; border.color: repl.activeFocus ? ide.colors.accent : ide.colors.border_soft }
                    }
                    FlatButton {
                        text: "Replace All"
                        implicitHeight: 26
                        enabled: query.text !== ""
                        onClicked: ide.call("replace_in_workspace", [query.text, repl.text, sv.optCase, sv.optRegex, sv.optWhole])
                    }
                }
            }
        }
        RowLayout {
            Layout.leftMargin: 28
            Layout.rightMargin: 10
            visible: ide.state.searchScope !== ""
            Text { Layout.fillWidth: true; text: "in " + ide.state.searchScope; color: ide.colors.fg_dim; font.pixelSize: 11; elide: Text.ElideMiddle }
            IconButton { width: 18; height: 18; iconSize: 10; icon: "close"; tip: "Search the whole workspace"; onClicked: { ide.call("clear_search_scope", []); sv.run() } }
        }
        Text {
            Layout.leftMargin: 28
            text: ide.state.searchBusy ? "Searching…" : ide.state.searchSummary
            color: ide.colors.fg_faint
            font.pixelSize: 11
            visible: text !== ""
        }
        ListView {
            id: results
            objectName: "searchResults"
            Layout.fillWidth: true
            Layout.leftMargin: 6
            Layout.rightMargin: 6
            Layout.fillHeight: true
            clip: true
            model: searchModel
            ScrollBar.vertical: ScrollBar { }
            delegate: Rectangle {
                id: sr
                required property string kind
                required property string path
                required property string rel
                required property int line
                required property int col
                required property string text
                required property int count
                width: results.width
                height: 24
                radius: 7
                color: srh.hovered ? ide.colors.hover : "transparent"
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: sr.kind === "file" ? 12 : 30
                    anchors.rightMargin: 10
                    spacing: 6
                    Text {
                        Layout.fillWidth: true
                        text: sr.kind === "file" ? sr.rel : sr.text
                        color: sr.kind === "file" ? ide.colors.fg : ide.colors.fg_dim
                        font.pixelSize: 12
                        font.family: sr.kind === "file" ? ide.state.uiFamily : ide.state.monoFamily
                        elide: Text.ElideRight
                    }
                    Text {
                        text: sr.kind === "file" ? sr.count : sr.line
                        color: ide.colors.fg_faint
                        font.pixelSize: 10
                    }
                }
                HoverHandler { id: srh; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: sr.kind === "file" ? ide.call("open_file", [sr.path]) : ide.call("open_problem", [sr.path, sr.line, sr.col + 1]) }
            }
        }
    }
}
