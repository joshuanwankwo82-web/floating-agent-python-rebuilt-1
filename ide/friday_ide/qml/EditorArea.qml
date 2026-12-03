import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Tabs + breadcrumb + (code editor | media viewer | empty state).
Rectangle {
    id: area
    radius: 14
    color: ide.colors.editor
    border.color: ide.colors.border_soft
    clip: true
    function focusEditor() { if (ide.state.currentKind === "file") code.focusEditor() }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 1
        spacing: 0

        // ---- tabs (pills) -----------------------------------------------------
        Item {
            Layout.fillWidth: true
            Layout.preferredHeight: 42
            visible: tabsModel.count > 0
            ListView {
                id: tabs
                objectName: "editorTabs"
                anchors.fill: parent
                anchors.leftMargin: 7
                anchors.rightMargin: 7
                anchors.topMargin: 6
                anchors.bottomMargin: 6
                orientation: ListView.Horizontal
                spacing: 4
                model: tabsModel
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                currentIndex: ide.state.currentIndex
                onCurrentIndexChanged: positionViewAtIndex(currentIndex, ListView.Contain)
                delegate: Rectangle {
                    id: tab
                    required property int index
                    required property string name
                    required property string path
                    required property bool modified
                    required property bool conflict
                    required property string tint
                    required property string mono
                    readonly property bool current: index === ide.state.currentIndex
                    width: Math.min(240, tabRow.implicitWidth + 22)
                    height: tabs.height
                    radius: 9
                    color: current ? ide.colors.tab_active : (th.hovered ? ide.colors.hover : "transparent")
                    border.color: current ? ide.colors.border : "transparent"
                    Behavior on color { ColorAnimation { duration: 110 } }
                    RowLayout {
                        id: tabRow
                        anchors.fill: parent
                        anchors.leftMargin: 10
                        anchors.rightMargin: 6
                        spacing: 7
                        FileBadge { mono: tab.mono; tint: tab.tint }
                        Text {
                            Layout.fillWidth: true
                            Layout.maximumWidth: 170
                            text: tab.name
                            color: tab.current ? ide.colors.fg_bright : ide.colors.tab_in_fg
                            font.pixelSize: 12
                            font.weight: tab.current ? Font.DemiBold : Font.Normal
                            font.italic: tab.conflict
                            elide: Text.ElideMiddle
                        }
                        Item {
                            Layout.preferredWidth: 18; Layout.preferredHeight: 18
                            Rectangle {
                                anchors.centerIn: parent
                                width: 8; height: 8; radius: 4
                                color: tab.conflict ? ide.colors.warn : ide.colors.fg_dim
                                visible: (tab.modified || tab.conflict) && !closeHover.hovered
                            }
                            IconButton {
                                id: closeBtn
                                anchors.fill: parent
                                iconSize: 10
                                radius: 6
                                icon: "close"
                                visible: closeHover.hovered || ((tab.current || th.hovered) && !tab.modified && !tab.conflict)
                                onClicked: ide.call("close_tab", [tab.index])
                            }
                            HoverHandler { id: closeHover }
                        }
                    }
                    HoverHandler { id: th }
                    TapHandler {
                        acceptedButtons: Qt.LeftButton | Qt.MiddleButton
                        onTapped: (ev, button) => button === Qt.MiddleButton
                                  ? ide.call("close_tab", [tab.index]) : ide.call("switch_tab", [tab.index])
                    }
                    TapHandler {
                        acceptedButtons: Qt.RightButton
                        onTapped: { tabMenu.tabIndex = tab.index; tabMenu.tabPath = tab.path; tabMenu.popup() }
                    }
                }
            }
        }
        Rectangle {
            Layout.fillWidth: true
            Layout.leftMargin: 12
            Layout.rightMargin: 12
            Layout.preferredHeight: 1
            color: ide.colors.border_soft
            visible: tabsModel.count > 0
        }

        // ---- breadcrumb -----------------------------------------------------
        Item {
            Layout.fillWidth: true
            Layout.preferredHeight: 26
            visible: tabsModel.count > 0
            Text {
                anchors.left: parent.left
                anchors.leftMargin: 16
                anchors.right: parent.right
                anchors.rightMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                text: ide.state.crumb
                color: ide.colors.fg_faint
                font.pixelSize: 11
                elide: Text.ElideLeft
            }
        }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: ide.state.currentKind === "file" ? 1
                        : ide.state.currentKind === "media" ? 2
                        : ide.state.currentKind === "3d" ? 3 : 0

            EmptyState { }
            EditorView { id: code }
            MediaView { }

            // 3D model viewer (GLB / glTF / FBX / OBJ). Loaded through a
            // Loader so a machine without Qt WebEngine degrades to a
            // card (same pattern as the PDF pane) instead of breaking the IDE.
            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Loader {
                    id: v3dLoader
                    anchors.fill: parent
                    active: ide.state.currentKind === "3d"
                    source: "Viewer3D.qml"
                }
                ColumnLayout {
                    anchors.centerIn: parent
                    visible: v3dLoader.status === Loader.Error
                    spacing: 12
                    Text { text: "The 3D viewer (Qt WebEngine) isn't available in this install."; color: ide.colors.fg_dim; Layout.alignment: Qt.AlignHCenter }
                    FlatButton { Layout.alignment: Qt.AlignHCenter; text: "Open with the system viewer"; primary: true; onClicked: ide.call("open_externally", []) }
                }
            }
        }
    }

    IdeMenu {
        id: tabMenu
        property int tabIndex: -1
        property string tabPath: ""
        IdeMenuItem { text: "Close"; shortcutText: "Ctrl+W"; run: () => ide.call("close_tab", [tabMenu.tabIndex]) }
        IdeMenuItem { text: "Close Others"; run: () => ide.call("close_others", [tabMenu.tabIndex]) }
        IdeMenuItem { text: "Close All"; run: () => ide.call("close_all_tabs", []) }
        MenuSeparator { contentItem: Rectangle { implicitHeight: 1; color: ide.colors.border_soft } }
        IdeMenuItem { text: "Rename…"; enabled: tabMenu.tabPath !== ""; run: () => ide.call("rename_current", [tabMenu.tabIndex]) }
        MenuSeparator { contentItem: Rectangle { implicitHeight: 1; color: ide.colors.border_soft } }
        IdeMenuItem { text: "Copy Path"; enabled: tabMenu.tabPath !== ""; run: () => ide.call("copy_path", [tabMenu.tabPath, false]) }
        IdeMenuItem { text: "Copy Relative Path"; enabled: tabMenu.tabPath !== ""; run: () => ide.call("copy_path", [tabMenu.tabPath, true]) }
        IdeMenuItem { text: "Reveal in Explorer"; enabled: tabMenu.tabPath !== ""; run: () => ide.call("reveal_in_tree", [tabMenu.tabPath]) }
        IdeMenuItem { text: "Reveal in File Manager"; enabled: tabMenu.tabPath !== ""; run: () => ide.call("reveal_in_file_manager", [tabMenu.tabPath]) }
    }

    // Drag & drop files/folders onto the editor/empty canvas to import
    // into the workspace root and open immediately.
    DropArea {
        id: editorDrop
        objectName: "editorDropArea"
        anchors.fill: parent
        z: 40
        onEntered: (drag) => {
            if (!drag.hasUrls) drag.accepted = false
        }
        onDropped: (drop) => {
            if (!drop.hasUrls) return
            const urls = []
            for (let i = 0; i < drop.urls.length; ++i)
                urls.push(drop.urls[i].toString())
            ide.call("drop_paths", [urls, ""])
            drop.acceptProposedAction()
        }
        Rectangle {
            objectName: "dropOverlay"
            anchors.fill: parent
            anchors.margins: 8
            radius: 12
            visible: editorDrop.containsDrag
            color: Qt.rgba(0.08, 0.11, 0.17, 0.72)
            border.width: 1.5
            border.color: ide.colors.accent
            Rectangle {
                anchors.centerIn: parent
                width: Math.min(parent.width - 40, 320)
                height: 112
                radius: 14
                color: ide.colors.panel
                border.color: ide.colors.border
                ColumnLayout {
                    anchors.centerIn: parent
                    spacing: 8
                    Rectangle {
                        Layout.alignment: Qt.AlignHCenter
                        width: 38; height: 38; radius: 11
                        color: ide.colors.input
                        border.color: ide.colors.border
                        Icon { anchors.centerIn: parent; width: 18; height: 18; name: "upload"; color: ide.colors.accent }
                    }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: "Drop files or folders into workspace"
                        color: ide.colors.fg
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                    }
                    Text {
                        Layout.alignment: Qt.AlignHCenter
                        text: ide.state.noFolder ? "Creates or opens a workspace automatically" : ("Adds to " + ide.state.workspaceName)
                        color: ide.colors.fg_faint
                        font.pixelSize: 11
                    }
                }
            }
        }
    }
}
