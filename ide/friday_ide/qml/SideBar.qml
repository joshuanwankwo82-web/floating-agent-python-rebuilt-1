import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Side bar card: Explorer / Search / Source Control / Run & Debug /
// Extensions. Header = bold title + muted subtitle + a 1 px rule, the
// same section language as the Chat and Settings panels.
Rectangle {
    id: side
    radius: 14
    color: ide.colors.sidebar
    border.color: ide.colors.border_soft
    clip: true
    readonly property string mode: ide.state.sidebarMode
    readonly property var titles: ({ explorer: "Explorer", search: "Search", git: "Source Control",
                                     run: "Run and Debug", extensions: "Extensions" })
    readonly property var icons: ({ explorer: "files", search: "search", git: "git",
                                    run: "debug", extensions: "extensions" })
    readonly property string subtitle: {
        const s = ide.state
        switch (side.mode) {
        case "explorer": return s.noFolder ? "No folder open" : (s.workspaceName || "")
        case "search": return "Find and replace across files"
        case "git": return s.gitBranch ? "On branch " + s.gitBranch : "Track and commit your work"
        case "run": return "Tasks, breakpoints and the debugger"
        case "extensions": return "Language tools for the editor"
        }
        return ""
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.topMargin: 1
        anchors.bottomMargin: 1
        spacing: 0

        // ---- header ------------------------------------------------------
        RowLayout {
            Layout.fillWidth: true
            Layout.preferredHeight: 58
            Layout.leftMargin: 14
            Layout.rightMargin: 8
            spacing: 10
            Rectangle {
                Layout.preferredWidth: 30; Layout.preferredHeight: 30
                radius: 10
                color: ide.colors.editor
                border.color: ide.colors.border_soft
                Icon {
                    anchors.centerIn: parent
                    width: 16; height: 16
                    name: side.icons[side.mode] || "files"
                    color: ide.colors.fg
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 1
                Text {
                    Layout.fillWidth: true
                    text: side.titles[side.mode] || ""
                    color: ide.colors.fg
                    font.pixelSize: 14
                    font.bold: true
                    elide: Text.ElideRight
                }
                Text {
                    Layout.fillWidth: true
                    text: side.subtitle
                    color: ide.colors.fg_faint
                    font.pixelSize: 11
                    elide: Text.ElideRight
                    visible: text !== ""
                }
            }
            Row {
                spacing: 0
                visible: side.mode === "explorer" && !ide.state.noFolder
                IconButton { icon: "new-file"; tip: "New File"; width: 26; height: 26; radius: 8; onClicked: ide.call("fs_new_file", [ide.state.rootDir]) }
                IconButton { icon: "new-folder"; tip: "New Folder"; width: 26; height: 26; radius: 8; onClicked: ide.call("fs_new_folder", [ide.state.rootDir]) }
                IconButton { icon: "refresh"; tip: "Refresh"; width: 26; height: 26; radius: 8; onClicked: ide.call("refresh_explorer", []) }
                IconButton { icon: "collapse"; tip: "Collapse All"; width: 26; height: 26; radius: 8; onClicked: ide.call("collapse_all", []) }
            }
        }
        Rectangle {
            Layout.fillWidth: true
            Layout.leftMargin: 14
            Layout.rightMargin: 14
            Layout.bottomMargin: 6
            Layout.preferredHeight: 1
            color: ide.colors.border_soft
        }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: ["explorer", "search", "git", "run", "extensions"].indexOf(side.mode)

            ExplorerView { }
            SearchView { }
            GitView { }
            RunView { }
            ExtensionsView { }
        }
    }
}
