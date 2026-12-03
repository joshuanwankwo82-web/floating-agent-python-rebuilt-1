import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Explorer: the workspace tree (flat model, indented rows). Open files
// live in the tab strip -- there is deliberately no OPEN EDITORS section.
Item {
    id: view
    property string menuPath: ""
    property bool menuIsDir: false
    property string dropTargetPath: ""
    property string dropTargetLabel: ""

    Connections {
        target: ide
        function onEditorCommand(name, args) {
            if (name === "revealTreeRow") tree.positionViewAtIndex(args[0], ListView.Contain)
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // ---- workspace -----------------------------------------------------
        SectionHeader {
            id: wsHeader
            Layout.fillWidth: true
            title: ide.state.noFolder ? "NO FOLDER OPENED" : ide.state.workspaceName
            expanded: true
        }

        // no folder open yet: friendly prompt instead of a meaningless temp tree
        ColumnLayout {
            Layout.fillWidth: true
            Layout.margins: 16
            visible: wsHeader.expanded && ide.state.noFolder
            spacing: 10
            Text {
                Layout.fillWidth: true
                text: "You have not yet opened a folder."
                color: ide.colors.fg_dim
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }
            FlatButton { Layout.fillWidth: true; text: "Open Folder"; primary: true; onClicked: ide.call("open_folder_dialog", []) }
            FlatButton { Layout.fillWidth: true; text: "Clone Repository"; onClicked: ide.call("clone_repository_dialog", []) }
        }

        ListView {
            id: tree
            objectName: "explorerTree"
            Layout.fillWidth: true
            Layout.leftMargin: 6
            Layout.rightMargin: 6
            Layout.bottomMargin: 6
            Layout.fillHeight: true
            visible: wsHeader.expanded && !ide.state.noFolder
            clip: true
            model: treeModel
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
            // keyboard: arrows move, Enter opens / toggles, F2 renames, Del deletes
            currentIndex: -1
            keyNavigationEnabled: true
            highlightFollowsCurrentItem: false
            activeFocusOnTab: true
            function selPath() { return currentIndex >= 0 && currentIndex < count ? treeModel.get(currentIndex).path : "" }
            Keys.onPressed: (event) => {
                const p = selPath()
                if (p === "") return
                if (event.key === Qt.Key_F2) { ide.call("fs_rename", [p]); event.accepted = true }
                else if (event.key === Qt.Key_Delete) { ide.call("fs_delete", [p]); event.accepted = true }
                else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) { ide.call("tree_activate", [p]); event.accepted = true }
            }
            delegate: Rectangle {
                id: row
                required property int index
                required property string name
                required property string path
                required property int depth
                required property bool isDir
                required property bool expanded
                required property string tint
                required property string mono
                required property string badge
                required property bool agent
                required property int guideHi
                readonly property bool isCurrent: !isDir && tabsModel.count > 0 && ide.state.currentIndex >= 0
                                                  && tabsModel.get(ide.state.currentIndex).path === path
                width: ListView.view.width
                height: 24
                radius: 7
                readonly property bool isDropTarget: explorerDrop.containsDrag && row.isDir && view.dropTargetPath === row.path
                border.width: isDropTarget ? 1 : (row.ListView.view.activeFocus && row.ListView.isCurrentItem ? 1 : 0)
                border.color: ide.colors.accent
                color: isDropTarget ? Qt.rgba(0.23, 0.51, 0.96, 0.24)
                     : agent ? Qt.rgba(0.23, 0.51, 0.96, 0.22)
                     : isCurrent ? ide.colors.list_sel
                     : (rh.hovered ? ide.colors.hover : "transparent")
                Behavior on color { ColorAnimation { duration: 200 } }

                // indent guides (the active file's folder chain is highlighted)
                Repeater {
                    model: row.depth
                    Rectangle {
                        required property int index
                        objectName: "indentGuide"
                        readonly property bool active: index < row.guideHi
                        x: 17 + index * 14
                        width: 1
                        height: row.height
                        color: active ? ide.colors.fg_faint : ide.colors.border_soft
                    }
                }
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 8 + row.depth * 14
                    anchors.rightMargin: 8
                    spacing: 4
                    Icon {
                        Layout.preferredWidth: 12; Layout.preferredHeight: 12
                        name: row.expanded ? "chevron-down" : "chevron-right"
                        color: ide.colors.fg_faint
                        opacity: row.isDir ? 1 : 0
                    }
                    FileBadge { folder: row.isDir; open: row.expanded; mono: row.mono; tint: row.tint }
                    Text {
                        Layout.fillWidth: true
                        text: row.name
                        color: row.badge === "M" ? ide.colors.warn : row.badge === "C" ? ide.colors.success : ide.colors.fg
                        font.pixelSize: 12
                        elide: Text.ElideRight
                    }
                    Text {
                        text: row.badge
                        visible: row.badge !== "" && !row.isDir
                        color: row.badge === "M" ? ide.colors.warn : ide.colors.success
                        font.pixelSize: 10
                        font.bold: true
                    }
                    Rectangle {
                        visible: row.badge !== "" && row.isDir
                        width: 5; height: 5; radius: 3
                        color: row.badge === "M" ? ide.colors.warn : ide.colors.success
                    }
                }
                HoverHandler { id: rh }
                TapHandler {
                    acceptedButtons: Qt.LeftButton
                    onTapped: { const lv = row.ListView.view; lv.currentIndex = row.index; ide.call("tree_activate", [row.path]); lv.forceActiveFocus() }
                }
                TapHandler {
                    acceptedButtons: Qt.RightButton
                    onTapped: (ev) => {
                        row.ListView.view.currentIndex = row.index
                        view.menuPath = row.path
                        view.menuIsDir = row.isDir
                        ctx.popup()
                    }
                }
            }
            // right-click on empty space = workspace root
            TapHandler {
                acceptedButtons: Qt.RightButton
                onTapped: { view.menuPath = ide.state.rootDir; view.menuIsDir = true; ctx.popup() }
            }
        }
    }

    // Drag & drop files/folders from the OS straight into the workspace
    // (or into whichever Explorer folder row is hovered).
    DropArea {
        id: explorerDrop
        objectName: "explorerDropArea"
        anchors.fill: parent
        z: 30
        function updateTarget(mx, my) {
            if (ide.state.noFolder || !tree.visible) {
                view.dropTargetPath = ""
                view.dropTargetLabel = ide.state.noFolder ? "new workspace" : ide.state.workspaceName
                return
            }
            const pt = view.mapToItem(tree, mx, my)
            const idx = (pt.x >= 0 && pt.y >= 0 && pt.x <= tree.width && pt.y <= tree.height)
                        ? tree.indexAt(pt.x, pt.y + tree.contentY) : -1
            if (idx >= 0 && idx < treeModel.count) {
                const rec = treeModel.get(idx)
                if (rec.isDir) {
                    view.dropTargetPath = rec.path
                    view.dropTargetLabel = rec.name + "/"
                    return
                }
                const slash = Math.max(rec.path.lastIndexOf("/"), rec.path.lastIndexOf("\\"))
                const parentDir = slash > 0 ? rec.path.slice(0, slash) : ""
                if (parentDir !== "" && parentDir !== ide.state.rootDir) {
                    const pSlash = Math.max(parentDir.lastIndexOf("/"), parentDir.lastIndexOf("\\"))
                    view.dropTargetPath = parentDir
                    view.dropTargetLabel = parentDir.slice(pSlash + 1) + "/"
                    return
                }
            }
            view.dropTargetPath = ""
            view.dropTargetLabel = ide.state.workspaceName
        }
        onEntered: (drag) => {
            if (!drag.hasUrls) { drag.accepted = false; return }
            updateTarget(drag.x, drag.y)
        }
        onPositionChanged: (drag) => updateTarget(drag.x, drag.y)
        onExited: { view.dropTargetPath = ""; view.dropTargetLabel = "" }
        onDropped: (drop) => {
            if (!drop.hasUrls) return
            const urls = []
            for (let i = 0; i < drop.urls.length; ++i)
                urls.push(drop.urls[i].toString())
            const target = view.dropTargetPath
            view.dropTargetPath = ""
            view.dropTargetLabel = ""
            ide.call("drop_paths", [urls, target])
            drop.acceptProposedAction()
        }
        Rectangle {
            anchors.fill: parent
            anchors.margins: 4
            radius: 10
            visible: explorerDrop.containsDrag
            color: Qt.rgba(0.23, 0.51, 0.96, 0.10)
            border.width: 1.5
            border.color: ide.colors.accent
            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 10
                width: Math.min(parent.width - 16, dropHintRow.implicitWidth + 20)
                height: 28
                radius: 8
                color: ide.colors.panel
                border.color: ide.colors.accent
                RowLayout {
                    id: dropHintRow
                    anchors.centerIn: parent
                    spacing: 6
                    Icon { width: 13; height: 13; name: "upload"; color: ide.colors.accent }
                    Text {
                        text: "Drop into " + (view.dropTargetLabel || ide.state.workspaceName || "workspace")
                        color: ide.colors.fg
                        font.pixelSize: 11
                        elide: Text.ElideMiddle
                        Layout.maximumWidth: 190
                    }
                }
            }
        }
    }

    IdeMenu {
        id: ctx
        IdeMenuItem { text: "New File…"; run: () => ide.call("fs_new_file", [view.menuPath]) }
        IdeMenuItem { text: "New Folder…"; run: () => ide.call("fs_new_folder", [view.menuPath]) }
        MenuSeparator { contentItem: Rectangle { implicitHeight: 1; color: ide.colors.border_soft } }
        IdeMenuItem { text: "Open"; visible: !view.menuIsDir; height: visible ? implicitHeight : 0; run: () => ide.call("open_file", [view.menuPath]) }
        IdeMenuItem { text: "Open in Terminal"; run: () => ide.call("open_in_terminal", [view.menuPath]) }
        IdeMenuItem { text: "Find in Folder…"; visible: view.menuIsDir; height: visible ? implicitHeight : 0; run: () => ide.call("find_in_folder", [view.menuPath]) }
        IdeMenuItem { text: "Reveal in File Manager"; run: () => ide.call("reveal_in_file_manager", [view.menuPath]) }
        MenuSeparator { contentItem: Rectangle { implicitHeight: 1; color: ide.colors.border_soft } }
        IdeMenuItem { text: "Cut"; run: () => ide.call("fs_clip_set", [view.menuPath, "cut"]) }
        IdeMenuItem { text: "Copy"; run: () => ide.call("fs_clip_set", [view.menuPath, "copy"]) }
        IdeMenuItem { text: "Paste"; run: () => ide.call("fs_paste", [view.menuPath]) }
        IdeMenuItem { text: "Duplicate"; run: () => ide.call("fs_duplicate", [view.menuPath]) }
        MenuSeparator { contentItem: Rectangle { implicitHeight: 1; color: ide.colors.border_soft } }
        IdeMenuItem { text: "Copy Path"; run: () => ide.call("copy_path", [view.menuPath, false]) }
        IdeMenuItem { text: "Copy Relative Path"; run: () => ide.call("copy_path", [view.menuPath, true]) }
        MenuSeparator { contentItem: Rectangle { implicitHeight: 1; color: ide.colors.border_soft } }
        IdeMenuItem { text: "Rename…"; run: () => ide.call("fs_rename", [view.menuPath]) }
        IdeMenuItem { text: "Delete"; run: () => ide.call("fs_delete", [view.menuPath]) }
    }
}
