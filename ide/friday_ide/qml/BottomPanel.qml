import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Problems / Output / Debug Console / Terminal, as a rounded card with a
// segmented tab control (the Settings panel's tab language).
Rectangle {
    id: panel
    radius: 14
    color: ide.colors.panel
    border.color: ide.colors.border_soft
    clip: true
    readonly property var tabs: [
        { id: "problems", label: "Problems", icon: "warning" },
        { id: "output", label: "Output", icon: "output" },
        { id: "debug", label: "Debug Console", icon: "debug" },
        { id: "terminal", label: "Terminal", icon: "terminal" }
    ]
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 1
        spacing: 0
        RowLayout {
            Layout.fillWidth: true
            Layout.preferredHeight: 44
            Layout.leftMargin: 8
            Layout.rightMargin: 8
            spacing: 4

            // segmented control
            Rectangle {
                Layout.preferredHeight: 30
                Layout.preferredWidth: seg.implicitWidth + 6
                radius: 10
                color: ide.colors.editor
                border.color: ide.colors.border_soft
                Row {
                    id: seg
                    anchors.centerIn: parent
                    spacing: 2
                    Repeater {
                        model: panel.tabs
                        delegate: Rectangle {
                            id: tabItem
                            required property var modelData
                            readonly property bool current: ide.state.panelTab === modelData.id
                            readonly property int badge: modelData.id === "problems"
                                ? (ide.state.errorCount || 0) + (ide.state.warningCount || 0) : 0
                            height: 24
                            width: tabRow.implicitWidth + 20
                            radius: 8
                            color: current ? ide.colors.tab_active : (tabHover.hovered ? ide.colors.hover : "transparent")
                            border.color: current ? ide.colors.border : "transparent"
                            Behavior on color { ColorAnimation { duration: 110 } }
                            Row {
                                id: tabRow
                                anchors.centerIn: parent
                                spacing: 6
                                Icon {
                                    width: 13; height: 13
                                    anchors.verticalCenter: parent.verticalCenter
                                    name: tabItem.modelData.icon
                                    color: tabItem.current ? ide.colors.fg_bright : ide.colors.fg_faint
                                }
                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: tabItem.modelData.label
                                    color: tabItem.current ? ide.colors.fg_bright : ide.colors.fg_dim
                                    font.pixelSize: 12
                                    font.weight: tabItem.current ? Font.Bold : Font.Normal
                                }
                                Rectangle {
                                    visible: tabItem.badge > 0
                                    anchors.verticalCenter: parent.verticalCenter
                                    height: 16; width: Math.max(18, bt.implicitWidth + 10)
                                    radius: 8
                                    color: (ide.state.errorCount || 0) > 0 ? Qt.rgba(0.83, 0.61, 0.62, 0.22) : ide.colors.accent_btn
                                    Text {
                                        id: bt
                                        anchors.centerIn: parent
                                        text: tabItem.badge
                                        color: (ide.state.errorCount || 0) > 0 ? ide.colors.danger : ide.colors.fg_dim
                                        font.pixelSize: 10; font.bold: true
                                    }
                                }
                            }
                            HoverHandler { id: tabHover; cursorShape: Qt.PointingHandCursor }
                            TapHandler { onTapped: ide.call("show_panel", [tabItem.modelData.id]) }
                        }
                    }
                }
            }
            Item { Layout.fillWidth: true }
            IconButton { icon: "trash"; tip: "Clear"; radius: 8; onClicked: ide.call("clear_panel", [ide.state.panelTab]) }
            IconButton { icon: "stop"; tip: "Stop (Ctrl+.)"; radius: 8; visible: (ide.state.taskLabel || "") !== ""; onClicked: ide.call("stop_task", []) }
            IconButton { icon: ide.state.panelMaximized ? "chevron-down" : "chevron-up"; tip: ide.state.panelMaximized ? "Shrink panel" : "Expand panel"; radius: 8; onClicked: ide.call("toggle_panel_maximized", []) }
            IconButton { icon: "close"; tip: "Close panel"; radius: 8; onClicked: ide.call("toggle_panel", []) }
        }
        Rectangle {
            Layout.fillWidth: true
            Layout.leftMargin: 12
            Layout.rightMargin: 12
            Layout.preferredHeight: 1
            color: ide.colors.border_soft
        }
        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.leftMargin: 4
            Layout.rightMargin: 4
            Layout.bottomMargin: 6
            currentIndex: ["problems", "output", "debug", "terminal"].indexOf(ide.state.panelTab)
            ProblemsView { }
            OutputView { }
            DebugConsoleView { }
            TerminalView { }
        }
    }
}
