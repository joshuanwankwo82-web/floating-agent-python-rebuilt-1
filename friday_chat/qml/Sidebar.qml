import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Brand, New conversation, search, the conversation list and the
// workspace/identity footer.
Rectangle {
    id: side
    objectName: "sidebar"
    signal newRequested()
    signal switchRequested(string convId)
    signal deleteRequested(string convId)
    signal aboutRequested()

    color: chat.sidebar
    radius: 15
    // fully off-screen (closed drawer): don't draw at all
    visible: x + width > 0

    ColumnLayout {
        anchors { fill: parent; topMargin: 24; bottomMargin: 18 }
        spacing: 0

        // -- brand --------------------------------------------------------
        RowLayout {
            Layout.leftMargin: 20
            Layout.rightMargin: 20
            spacing: 11
            Rectangle {
                width: 39; height: 39; radius: 13
                color: chat.surface
                border.color: chat.border
                Icon { anchors.centerIn: parent; name: "spark"; size: 22; color: chat.accent }
            }
            Text { text: "friday"; color: chat.text; font.pixelSize: 22; font.bold: true }
            Item { Layout.fillWidth: true }
        }

        // -- new conversation ---------------------------------------------
        Rectangle {
            id: newBtn
            objectName: "newConversation"
            Layout.fillWidth: true
            Layout.leftMargin: 16
            Layout.rightMargin: 16
            Layout.topMargin: 24
            height: 42
            radius: 11
            color: newHover.hovered ? chat.hover : chat.surface
            border.color: newHover.hovered ? chat.focus : chat.border
            scale: newTap.pressed ? 0.97 : 1
            Behavior on color { ColorAnimation { duration: 140 } }
            Behavior on border.color { ColorAnimation { duration: 140 } }
            Behavior on scale { NumberAnimation { duration: 110 } }
            RowLayout {
                anchors { fill: parent; leftMargin: 14; rightMargin: 12 }
                spacing: 9
                Icon { name: "plus"; size: 16; color: chat.body }
                Text { text: "New conversation"; color: chat.text; font.pixelSize: 13; Layout.fillWidth: true }
                Text { text: "Ctrl N"; color: chat.muted; font.pixelSize: 10 }
            }
            HoverHandler { id: newHover; cursorShape: Qt.PointingHandCursor }
            TapHandler { id: newTap; onTapped: side.newRequested() }
        }

        // -- search ---------------------------------------------------------
        Rectangle {
            Layout.fillWidth: true
            Layout.leftMargin: 16
            Layout.rightMargin: 16
            Layout.topMargin: 12
            height: 34
            radius: 10
            color: chat.input
            border.color: search.activeFocus ? chat.focus : chat.border_soft
            Behavior on border.color { ColorAnimation { duration: 160 } }
            Icon { id: searchIcon; anchors { left: parent.left; leftMargin: 11; verticalCenter: parent.verticalCenter } name: "search"; size: 14; color: chat.muted }
            TextField {
                id: search
                objectName: "searchField"
                anchors { left: searchIcon.right; leftMargin: 4; right: clearSearch.left; verticalCenter: parent.verticalCenter }
                placeholderText: "Search conversations"
                placeholderTextColor: chat.muted
                color: chat.text
                font.pixelSize: 12
                background: null
                selectByMouse: true
                selectionColor: chat.border
                text: backend.search
                onTextEdited: backend.setSearch(text)
                Keys.onEscapePressed: { backend.setSearch(""); focus = false }
            }
            IconButton {
                id: clearSearch
                anchors { right: parent.right; rightMargin: 3; verticalCenter: parent.verticalCenter }
                width: search.text.length ? 28 : 0
                height: 28
                visible: search.text.length > 0
                iconName: "x"; iconSize: 13
                onClicked: backend.setSearch("")
            }
        }

        Text {
            Layout.leftMargin: 23
            Layout.topMargin: 22
            Layout.bottomMargin: 8
            text: "CONVERSATIONS"
            color: chat.muted
            font.pixelSize: 10
            font.letterSpacing: 1.1
        }

        // -- list -------------------------------------------------------------
        ListView {
            id: list
            objectName: "conversationList"
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.leftMargin: 10
            Layout.rightMargin: 10
            clip: true
            spacing: 2
            model: backend.conversationList
            boundsBehavior: Flickable.StopAtBounds
            add: Transition {
                ParallelAnimation {
                    NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 240 }
                    NumberAnimation { property: "scale"; from: 0.96; to: 1; duration: 260; easing.type: Easing.OutCubic }
                }
            }
            displaced: Transition { NumberAnimation { properties: "y"; duration: 220; easing.type: Easing.OutCubic } }

            delegate: Item {
                id: row
                required property int index
                required property string convId
                required property string title
                required property string when
                required property string preview
                required property bool active
                required property bool pending
                width: ListView.view.width
                height: 54

                Rectangle {
                    anchors.fill: parent
                    radius: 10
                    color: row.active ? chat.selected
                         : rowHover.hovered ? Qt.rgba(1, 1, 1, 0.035) : "transparent"
                    Behavior on color { ColorAnimation { duration: 180 } }
                    Rectangle {          // accent tick on the active row
                        width: 3; radius: 2
                        height: row.active ? 18 : 0
                        anchors { left: parent.left; leftMargin: 3; verticalCenter: parent.verticalCenter }
                        color: chat.accent
                        Behavior on height { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                    }
                }
                ColumnLayout {
                    anchors { left: parent.left; right: trailing.left; leftMargin: 14; rightMargin: 6; verticalCenter: parent.verticalCenter }
                    spacing: 3
                    Text {
                        Layout.fillWidth: true
                        text: row.title
                        color: row.active ? chat.text : chat.body
                        font.pixelSize: 13
                        font.bold: row.active
                        elide: Text.ElideRight
                    }
                    Text {
                        Layout.fillWidth: true
                        text: row.preview
                        color: chat.muted
                        font.pixelSize: 11
                        elide: Text.ElideRight
                    }
                }
                Item {
                    id: trailing
                    anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter }
                    width: 34; height: 30
                    Text {
                        anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter }
                        text: row.when
                        color: chat.muted
                        font.pixelSize: 10
                        opacity: rowHover.hovered || row.pending ? 0 : 1
                        Behavior on opacity { NumberAnimation { duration: 140 } }
                    }
                    TypingDots {
                        anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter }
                        visible: row.pending && !rowHover.hovered
                        scale: 0.7
                    }
                    IconButton {
                        objectName: "rowDelete"
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        width: 30; height: 30; radius: 8
                        iconName: "trash"; iconSize: 14
                        tip: "Delete conversation"
                        opacity: rowHover.hovered ? 1 : 0
                        visible: opacity > 0.01
                        Behavior on opacity { NumberAnimation { duration: 140 } }
                        onClicked: side.deleteRequested(row.convId)
                    }
                }
                HoverHandler { id: rowHover; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: side.switchRequested(row.convId) }
            }

            Text {
                anchors.centerIn: parent
                visible: list.count === 0
                text: "No conversations match."
                color: chat.muted
                font.pixelSize: 12
            }
        }

        Rectangle { Layout.fillWidth: true; Layout.leftMargin: 20; Layout.rightMargin: 20; Layout.topMargin: 10; Layout.bottomMargin: 14; height: 1; color: chat.border_soft }

        // -- workspace / identity ---------------------------------------------
        RowLayout {
            Layout.leftMargin: 18
            Layout.rightMargin: 14
            spacing: 10
            Avatar {
                size: 34
                source: backend.presencePhoto
                initials: backend.presenceInitials
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Text {
                    Layout.fillWidth: true
                    text: backend.presenceName.length ? backend.presenceName : "Your workspace"
                    color: chat.body
                    font.pixelSize: 12
                    elide: Text.ElideRight
                }
                RowLayout {
                    spacing: 5
                    Icon { name: "lock"; size: 11; color: backend.canSave ? chat.muted : chat.warn }
                    Text {
                        objectName: "storageLabel"
                        text: backend.storageLabel
                        color: backend.canSave ? chat.muted : chat.warn
                        font.pixelSize: 11
                    }
                }
            }
            IconButton { iconName: "info"; iconSize: 16; tip: "About this panel"; onClicked: side.aboutRequested() }
        }
    }
}
