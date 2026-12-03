import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Status strip under the shell, on the window backdrop. Chips are small
// rounded pills that light up on hover; clickable where they act.
Item {
    id: sb
    implicitHeight: 28
    height: 28
    readonly property var st: ide.state

    component Chip: Item {
        id: chip
        property string text: ""
        property string icon: ""
        property color tint: ide.colors.status_fg
        property string tip: ""
        signal clicked()
        visible: text !== "" || icon !== ""
        implicitWidth: row.implicitWidth + 16
        implicitHeight: 22
        Rectangle {
            anchors.fill: parent
            radius: 7
            color: ch.hovered ? ide.colors.hover : "transparent"
            Behavior on color { ColorAnimation { duration: 110 } }
        }
        Row {
            id: row
            anchors.centerIn: parent
            spacing: 5
            Icon { visible: chip.icon !== ""; width: 12; height: 12; name: chip.icon; color: chip.tint; anchors.verticalCenter: parent.verticalCenter }
            Text { text: chip.text; color: chip.tint; font.pixelSize: 11; font.weight: Font.DemiBold; anchors.verticalCenter: parent.verticalCenter }
        }
        HoverHandler { id: ch; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: chip.clicked() }
        ToolTip.visible: tip !== "" && ch.hovered
        ToolTip.delay: 600
        ToolTip.text: tip
    }

    RowLayout {
        anchors.fill: parent
        spacing: 2
        Chip { icon: "branch"; text: st.gitBranch || ""; tip: "Source Control"; onClicked: ide.call("show_sidebar_mode", ["git"]) }
        Chip {
            icon: "error"; text: String(st.errorCount || 0)
            tint: (st.errorCount || 0) > 0 ? ide.colors.danger : ide.colors.status_fg
            tip: "Problems"; onClicked: ide.call("toggle_panel", ["problems"])
        }
        Chip {
            icon: "warning"; text: String(st.warningCount || 0)
            tint: (st.warningCount || 0) > 0 ? ide.colors.warn : ide.colors.status_fg
            tip: "Problems"; onClicked: ide.call("toggle_panel", ["problems"])
        }
        Chip {
            visible: st.agentStatus !== ""
            text: "Friday: " + st.agentStatus
            tint: ide.colors.accent
        }
        Chip { visible: (st.taskLabel || "") !== ""; icon: "run"; text: st.taskLabel || ""; tint: ide.colors.success; tip: "Stop (Ctrl+.)"; onClicked: ide.call("stop_task", []) }
        Item { Layout.fillWidth: true }
        Chip { visible: (st.serverUrl || "") !== ""; icon: "globe"; text: st.serverUrl || ""; tip: "Open in Browser"; onClicked: ide.call("open_in_browser", []) }
        Chip { text: st.statusPos; onClicked: ide.call("goto_line_dialog", []) }
        Chip { text: st.statusEnc }
        Chip { text: st.statusLang }
        Chip { text: Math.round(st.zoom * 100 / 0.75) + "%"; tip: "Zoom (Ctrl+= / Ctrl+-, Ctrl+0 resets)"; onClicked: ide.call("reset_zoom", []) }
        Chip { text: "Opacity " + Math.round(st.opacity * 100) + "%"; tip: "Click: more opaque · right-click: more transparent"; onClicked: ide.call("fade", [st.opacity >= 1 ? -0.55 : 0.1]) }
        Chip { text: st.theme.charAt(0).toUpperCase() + st.theme.slice(1); tip: "Cycle theme (Ctrl+Shift+T)"; onClicked: ide.call("cycle_theme", []) }
    }
}
