import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// SOURCE CONTROL: changes + Friday's GitHub actions (git_ops.py).
Item {
    readonly property var st: ide.state
    Flickable {
        anchors.fill: parent
        contentHeight: col.implicitHeight + 24
        clip: true
        ScrollBar.vertical: ScrollBar { }
        ColumnLayout {
            id: col
            x: 14
            width: parent.width - 28
            spacing: 8
            Item { height: 2 }
            // ---- no repository yet ----
            ColumnLayout {
                visible: !st.gitRepo
                Layout.fillWidth: true
                spacing: 8
                FlatButton { Layout.fillWidth: true; primary: true; text: "Initialize Repository"; onClicked: ide.call("git_init_repository", []) }
            }
            // ---- changes ----
            RowLayout {
                visible: st.gitRepo
                Layout.fillWidth: true
                Text { Layout.fillWidth: true; text: "CHANGES (" + st.gitChanges + ")"; color: ide.colors.fg_dim; font.pixelSize: 10; font.bold: true }
                IconButton { icon: "refresh"; tip: "Refresh"; width: 22; height: 22; iconSize: 13; onClicked: ide.call("refresh_git_view", []) }
            }
            Text { visible: st.gitRepo && st.gitChanges === 0; text: "Clean working tree"; color: ide.colors.fg_faint; font.pixelSize: 11 }
            Repeater {
                model: st.gitRepo ? changesModel : null
                delegate: Rectangle {
                    id: chg
                    required property string path
                    required property string rel
                    required property string name
                    required property string dir
                    required property string code
                    Layout.fillWidth: true
                    height: 30
                    radius: 7
                    color: crh.hovered ? ide.colors.hover : ide.colors.input
                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 8
                        anchors.rightMargin: 4
                        spacing: 6
                        Text { text: chg.name; color: ide.colors.fg; font.pixelSize: 12; elide: Text.ElideRight; Layout.maximumWidth: parent.width * 0.55 }
                        Text { Layout.fillWidth: true; text: chg.dir; color: ide.colors.fg_faint; font.pixelSize: 10; elide: Text.ElideLeft }
                        IconButton { visible: crh.hovered; width: 20; height: 20; iconSize: 11; icon: "refresh"; tip: "Discard changes"; onClicked: ide.call("git_discard", [chg.path]) }
                        Text { text: chg.code; color: chg.code === "M" ? ide.colors.warn : ide.colors.success; font.pixelSize: 11; font.bold: true; Layout.rightMargin: 4 }
                    }
                    HoverHandler { id: crh; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: ide.call("git_open_diff", [chg.path]) }
                }
            }
            // ---- Friday GitHub ----
            Rectangle { Layout.fillWidth: true; Layout.topMargin: 8; height: 1; color: ide.colors.border }
            Text { Layout.topMargin: 4; text: "FRIDAY GITHUB"; color: ide.colors.fg_dim; font.pixelSize: 10; font.bold: true }
            Text { Layout.fillWidth: true; text: st.gitIdentity; color: ide.colors.fg_faint; font.pixelSize: 10; wrapMode: Text.WordWrap }
            Text { visible: st.gitRemote !== ""; Layout.fillWidth: true; text: "origin  " + st.gitRemote; color: ide.colors.fg_faint; font.pixelSize: 10; elide: Text.ElideMiddle }
            Text { visible: st.gitBusy !== ""; text: st.gitBusy + "…"; color: ide.colors.accent; font.pixelSize: 11 }
            ColumnLayout {
                visible: st.gitRepo
                Layout.fillWidth: true
                spacing: 6
                FlatButton { Layout.fillWidth: true; primary: true; text: "Commit & Push…"; enabled: st.gitBusy === ""; onClicked: ide.call("github_commit_push_dialog", []) }
                FlatButton { Layout.fillWidth: true; text: "Commit…"; enabled: st.gitBusy === ""; onClicked: ide.call("github_commit_dialog", []) }
                RowLayout {
                    Layout.fillWidth: true
                    FlatButton { Layout.fillWidth: true; text: "Push"; enabled: st.gitBusy === ""; onClicked: ide.call("github_push", []) }
                    FlatButton { Layout.fillWidth: true; text: "Pull"; enabled: st.gitBusy === ""; onClicked: ide.call("github_pull", []) }
                }
                FlatButton { Layout.fillWidth: true; visible: st.gitIsGithub; text: "Open Pull Request…"; enabled: st.gitBusy === ""; onClicked: ide.call("github_pr_dialog", []) }
                FlatButton { Layout.fillWidth: true; visible: !st.gitHasRemote; text: "Publish to GitHub…"; enabled: st.gitBusy === ""; onClicked: ide.call("github_publish_dialog", []) }
            }
            ColumnLayout {
                visible: !st.gitRepo
                Layout.fillWidth: true
                spacing: 6
                FlatButton { Layout.fillWidth: true; text: "Clone Repository…"; onClicked: ide.call("clone_repository_dialog", []) }
                FlatButton { Layout.fillWidth: true; text: "Publish Workspace to GitHub…"; onClicked: ide.call("github_publish_dialog", []) }
            }
            Text {
                Layout.fillWidth: true
                Layout.topMargin: 6
                text: "GitHub commit/push/PR auth: the token on the selected account in Settings › Profile › GitHub authors."
                color: ide.colors.fg_faint
                font.pixelSize: 10
                wrapMode: Text.WordWrap
            }
        }
    }
}
