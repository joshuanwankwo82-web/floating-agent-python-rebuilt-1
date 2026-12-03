import QtQuick
import QtQuick.Controls.Basic

// The tabs, in the title bar. Each tab shrinks as more open; new tabs grow
// in, closed ones fold away. Friday's own tab carries his spark.
Item {
    id: strip
    readonly property int count: list.count
    readonly property real plusW: 34
    readonly property real tabW: count > 0
        ? Math.max(76, Math.min(228, (width - plusW - 6) / count)) : 228

    ListView {
        id: list
        objectName: "tabList"
        anchors { left: parent.left; top: parent.top; bottom: parent.bottom }
        width: Math.min(contentWidth, strip.width - strip.plusW - 4)
        orientation: ListView.Horizontal
        interactive: contentWidth > width
        boundsBehavior: Flickable.StopAtBounds
        clip: true
        spacing: 2
        model: backend.tabs
        currentIndex: backend.currentIndex
        highlightFollowsCurrentItem: false
        onCurrentIndexChanged: positionViewAtIndex(currentIndex, ListView.Contain)

        add: Transition {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 180 }
            NumberAnimation { property: "scale"; from: 0.9; to: 1; duration: 200; easing.type: Easing.OutCubic }
        }
        remove: Transition {
            NumberAnimation { property: "opacity"; to: 0; duration: 140 }
        }
        displaced: Transition {
            NumberAnimation { properties: "x"; duration: 200; easing.type: Easing.OutCubic }
        }

        delegate: Item {
            id: tabItem
            required property int index
            required property int tabId
            required property string title
            required property string url
            required property bool loading
            required property string icon
            required property bool friday
            readonly property bool current: tabId === backend.currentTabId
            width: strip.tabW
            height: list.height
            Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }

            Rectangle {
                id: body
                anchors { fill: parent; topMargin: 6 }
                radius: 9
                color: tabItem.current ? theme.editor : (tabHover.hovered ? theme.hover : "transparent")
                border.width: tabItem.current ? 1 : 0
                border.color: theme.border_soft
                Behavior on color { ColorAnimation { duration: 140 } }
                // square off the bottom so the current tab flows into the toolbar
                Rectangle {
                    visible: tabItem.current
                    anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
                    anchors.leftMargin: 1; anchors.rightMargin: 1
                    height: 10
                    color: theme.editor
                }

                Item {
                    id: favicon
                    anchors { left: parent.left; leftMargin: 10; verticalCenter: parent.verticalCenter; verticalCenterOffset: 1 }
                    width: 16; height: 16
                    // spinner while loading
                    Item {
                        anchors.fill: parent
                        visible: tabItem.loading
                        RotationAnimator on rotation { running: tabItem.loading; from: 0; to: 360; duration: 850; loops: Animation.Infinite }
                        Rectangle {
                            anchors.fill: parent; radius: 8; color: "transparent"
                            border.width: 2; border.color: Qt.rgba(0.5, 0.5, 0.5, 0.25)
                        }
                        Rectangle { width: 4; height: 4; radius: 2; x: 6; y: 0; color: theme.accent }
                    }
                    Image {
                        id: fav
                        anchors.fill: parent
                        visible: !tabItem.loading && status === Image.Ready
                        source: tabItem.icon
                        sourceSize: Qt.size(32, 32)
                        smooth: true
                        asynchronous: true
                    }
                    Icon {
                        anchors.centerIn: parent
                        visible: !tabItem.loading && fav.status !== Image.Ready
                        name: tabItem.url.length ? "globe" : "search"
                        size: 14
                        color: theme.fg_faint
                    }
                    // Friday's tab
                    Rectangle {
                        visible: tabItem.friday
                        width: 11; height: 11; radius: 5.5
                        x: 9; y: 9
                        color: theme.accent
                        border.width: 1.5; border.color: tabItem.current ? theme.editor : theme.panel
                        Icon { anchors.centerIn: parent; name: "spark"; size: 8; color: theme.editor }
                    }
                }

                Text {
                    id: label
                    anchors { left: favicon.right; leftMargin: 8; right: closeBtn.left; rightMargin: 4; verticalCenter: parent.verticalCenter; verticalCenterOffset: 1 }
                    text: tabItem.title.length ? tabItem.title
                        : (tabItem.url.length ? backend.hostOf(tabItem.url) || tabItem.url
                           : (tabItem.friday ? "Friday" : "New tab"))
                    color: tabItem.current ? theme.fg : theme.fg_dim
                    font.pixelSize: 12
                    elide: Text.ElideRight
                }

                Rectangle {
                    id: closeBtn
                    objectName: "tabClose"
                    anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter; verticalCenterOffset: 1 }
                    width: 20; height: 20; radius: 10
                    visible: tabItem.current || tabHover.hovered || strip.tabW > 120
                    opacity: tabItem.current || tabHover.hovered ? 1 : 0.0
                    color: closeHover.hovered ? theme.hover : "transparent"
                    Behavior on opacity { NumberAnimation { duration: 120 } }
                    Icon { anchors.centerIn: parent; name: "x"; size: 12; color: closeHover.hovered ? theme.fg : theme.fg_dim }
                    HoverHandler { id: closeHover }
                    TapHandler { onTapped: backend.closeTab(tabItem.tabId) }
                }

                HoverHandler { id: tabHover }
                TapHandler {
                    acceptedButtons: Qt.LeftButton | Qt.MiddleButton
                    onTapped: function(point, button) {
                        if (button === Qt.MiddleButton) backend.closeTab(tabItem.tabId)
                        else backend.activate(tabItem.tabId)
                    }
                }
                ToolTip.visible: tabHover.hovered && label.truncated
                ToolTip.delay: 600
                ToolTip.text: label.text
            }
        }
    }

    // New tab
    Rectangle {
        id: plus
        objectName: "newTabButton"
        anchors { left: list.right; leftMargin: 4; verticalCenter: parent.verticalCenter; verticalCenterOffset: 3 }
        width: 28; height: 28; radius: 14
        color: plusHover.hovered ? theme.hover : "transparent"
        Behavior on color { ColorAnimation { duration: 120 } }
        Icon { anchors.centerIn: parent; name: "plus"; size: 15; color: theme.fg_dim }
        HoverHandler { id: plusHover }
        TapHandler { onTapped: { backend.newTab("", true); win.focusAddressSoon() } }
        ToolTip.visible: plusHover.hovered
        ToolTip.delay: 600
        ToolTip.text: "New tab (Ctrl+T)"
    }
}
