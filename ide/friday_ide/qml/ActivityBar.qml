import QtQuick
import QtQuick.Layouts

// Left rail as a rounded card: bold icons, the active view gets a filled
// tile plus the Chat sidebar's little accent bar. Click the active one to
// hide the side bar.
Rectangle {
    id: rail
    implicitWidth: 52
    radius: 14
    color: ide.colors.sidebar
    border.color: ide.colors.border_soft

    component RailButton: Item {
        id: rb
        property string glyph: ""
        property string hint: ""
        property bool current: false
        signal clicked()
        Layout.alignment: Qt.AlignHCenter
        Layout.preferredWidth: 52
        Layout.preferredHeight: 44
        Rectangle {
            width: 3; height: rb.current ? 20 : 0
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
            radius: 1.5
            color: ide.colors.accent
            Behavior on height { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
        }
        IconButton {
            anchors.centerIn: parent
            width: 38; height: 38
            radius: 11
            icon: rb.glyph
            iconSize: 20
            tip: rb.hint
            active: rb.current
            hoverColor: ide.colors.list_sel
            onClicked: rb.clicked()
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.topMargin: 8
        anchors.bottomMargin: 8
        spacing: 2
        Repeater {
            model: [
                { mode: "explorer", icon: "files", tip: "Explorer (Ctrl+Shift+E)" },
                { mode: "search", icon: "search", tip: "Search (Ctrl+Shift+F)" },
                { mode: "git", icon: "git", tip: "Source Control" },
                { mode: "run", icon: "debug", tip: "Run and Debug" },
                { mode: "extensions", icon: "extensions", tip: "Extensions" }
            ]
            delegate: RailButton {
                required property var modelData
                glyph: modelData.icon
                hint: modelData.tip
                current: ide.state.sidebarVisible && ide.state.sidebarMode === modelData.mode
                onClicked: current ? ide.call("toggle_sidebar", []) : ide.call("show_sidebar_mode", [modelData.mode])
            }
        }
        Item { Layout.fillHeight: true }
        Rectangle {
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: 26; Layout.preferredHeight: 1
            Layout.bottomMargin: 6
            color: ide.colors.border_soft
        }
        RailButton {
            glyph: "terminal"; hint: "Toggle Panel (Ctrl+`)"
            current: ide.state.panelVisible
            onClicked: ide.call("toggle_panel", [])
        }
        RailButton {
            glyph: "settings"; hint: "Command Palette (Ctrl+Shift+P)"
            onClicked: ide.call("quick_open", [">"])
        }
    }
}
