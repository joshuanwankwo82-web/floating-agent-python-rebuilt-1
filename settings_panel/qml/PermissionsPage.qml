import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// "Permissions": everything Friday is allowed to do on this computer, one
// switch each, grouped by area. Backed by permissions.py through
// backend.permissionGroups / setPermission(); every change is saved at
// once and enforced immediately (tools a switch turns off are not even
// offered to the AI any more).
Item {
    id: page
    objectName: "permissionsPage"
    required property ConfirmDialog confirm

    readonly property int contentWidth: Math.min(width - 36, 1100)
    readonly property var groups: backend.permissionGroups      // fixed layout
    readonly property var states: backend.permissionStates      // live {id: {on, blocked}}
    function isOn(id) { const st = states[id]; return !!(st && st.on) }
    function isBlocked(id) { const st = states[id]; return !!(st && st.blocked) }
    function isEffective(id) { return isOn(id) && !isBlocked(id) }
    readonly property int allowed: backend.permissionsAllowed
    readonly property int total: backend.permissionsTotal
    property string filter: "all"        // all | on | off | used
    readonly property var usage: backend.permissionUsage        // {id: {count, last, tool}}
    property real now: Date.now()
    Timer { interval: 30000; running: page.visible; repeat: true; onTriggered: page.now = Date.now() }
    function ago(ms) {
        const s = Math.max(0, (page.now - ms) / 1000)
        if (s < 60) return "just now"
        if (s < 3600) return Math.floor(s / 60) + " min ago"
        if (s < 86400) return Math.floor(s / 3600) + " h ago"
        const d = Math.floor(s / 86400)
        return d === 1 ? "yesterday" : d + " days ago"
    }
    function usageText(id) {
        const u = usage[id]
        if (!u || !u.count) return "Not used yet"
        return "Used " + (u.count === 1 ? "once" : u.count + " times") + " \u00b7 " + ago(u.last)
    }
    property string query: ""

    function matches(p) {
        if (filter === "on" && !isEffective(p.id)) return false
        if (filter === "off" && isEffective(p.id)) return false
        if (filter === "used" && !(usage[p.id] && usage[p.id].count)) return false
        if (!query.length) return true
        const q = query.toLowerCase()
        return p.title.toLowerCase().indexOf(q) >= 0 || p.description.toLowerCase().indexOf(q) >= 0
    }
    function visibleCount(g) {
        let n = 0
        for (let i = 0; i < g.permissions.length; ++i) if (matches(g.permissions[i])) n++
        return n
    }
    readonly property int shownTotal: {
        let n = 0
        for (let i = 0; i < groups.length; ++i) n += visibleCount(groups[i])
        return n
    }

    // rows fade/slide in each time the page is opened
    property real intro: 0
    onVisibleChanged: if (visible) { intro = 0; introAnim.restart() }
    NumberAnimation { id: introAnim; target: page; property: "intro"; from: 0; to: 1; duration: 520; easing.type: Easing.OutCubic }
    Component.onCompleted: introAnim.restart()

    Flickable {
        id: flick
        objectName: "permissionsFlick"
        anchors { top: parent.top; bottom: parent.bottom; horizontalCenter: parent.horizontalCenter }
        width: page.contentWidth
        contentHeight: col.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        SmoothWheel { id: wheel; flick: flick }
        ScrollIndicator.vertical: ScrollIndicator {}

        ColumnLayout {
            id: col
            width: flick.width
            spacing: 12

            // == Header ======================================================
            Rectangle {
                objectName: "permissionsHeader"
                Layout.fillWidth: true
                Layout.topMargin: 6
                implicitHeight: headerCol.implicitHeight + 36
                radius: 12
                color: theme.panel
                border.color: theme.border_soft

                ColumnLayout {
                    id: headerCol
                    anchors { left: parent.left; right: parent.right; top: parent.top; margins: 18 }
                    spacing: 14

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 16

                        Rectangle {                         // shield badge
                            Layout.preferredWidth: 42
                            Layout.preferredHeight: 42
                            Layout.alignment: Qt.AlignVCenter
                            radius: 12
                            color: Qt.rgba(theme.accent.r, theme.accent.g, theme.accent.b, 0.14)
                            border.color: Qt.rgba(theme.accent.r, theme.accent.g, theme.accent.b, 0.35)
                            PermIcon { anchors.centerIn: parent; width: 22; height: 22; name: "shield"; color: theme.accent; lineWidth: 1.5 }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4
                            RowLayout {
                                spacing: 10
                                Text {
                                    text: "Permissions"
                                    color: theme.fg_bright
                                    font.pixelSize: 18
                                    font.bold: true
                                }
                                Rectangle {
                                    objectName: "permissionsOwnerNote"
                                    implicitWidth: ownerRow.implicitWidth + 14
                                    implicitHeight: 22
                                    radius: 11
                                    color: theme.input
                                    border.color: theme.border
                                    Row {
                                        id: ownerRow
                                        anchors.centerIn: parent
                                        spacing: 5
                                        PermIcon { anchors.verticalCenter: parent.verticalCenter; width: 12; height: 12; name: "lock"; color: theme.fg_dim; lineWidth: 1.8 }
                                        Text {
                                            anchors.verticalCenter: parent.verticalCenter
                                            text: "User-locked"
                                            color: theme.fg_dim
                                            font.pixelSize: 10
                                        }
                                    }
                                    HoverHandler { id: ownerHover }
                                    ToolTip.visible: ownerHover.hovered
                                    ToolTip.delay: 350
                                    ToolTip.text: "Only you can toggle permissions; Friday cannot edit this page."
                                }
                            }
                        }

                        // allowed counter
                        ColumnLayout {
                            Layout.alignment: Qt.AlignVCenter
                            spacing: 0
                            Text {
                                objectName: "permissionsCount"
                                Layout.alignment: Qt.AlignRight
                                property int shown: page.allowed
                                Behavior on shown { NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
                                text: shown + "<font color='" + theme.fg_faint + "'> / " + page.total + "</font>"
                                textFormat: Text.StyledText
                                color: theme.fg_bright
                                font.pixelSize: 22
                                font.bold: true
                            }
                            Text {
                                Layout.alignment: Qt.AlignRight
                                text: "active"
                                color: theme.fg_faint
                                font.pixelSize: 10
                            }
                        }
                    }

                    // one segment per permission
                    Row {
                        Layout.fillWidth: true
                        spacing: 3
                        Repeater {
                            model: page.total
                            Rectangle {
                                required property int index
                                width: (headerCol.width - 3 * (page.total - 1)) / Math.max(1, page.total)
                                height: 4
                                radius: 2
                                color: index < page.allowed ? theme.accent : theme.border
                                Behavior on color { ColorAnimation { duration: 260 } }
                            }
                        }
                    }

                    // filter + search + bulk actions
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10

                        Rectangle {                          // segmented filter
                            id: filterSeg
                            Layout.preferredWidth: 280
                            Layout.preferredHeight: 30
                            radius: 15
                            color: theme.input
                            border.color: theme.border
                            readonly property var opts: [["all", "All"], ["on", "Allowed"], ["off", "Off"], ["used", "Used"]]
                            Rectangle {
                                y: 3; height: parent.height - 6
                                width: parent.width / 4 - 2
                                radius: 12
                                x: 3 + (parent.width / 4 - 2) * ["all", "on", "off", "used"].indexOf(page.filter)
                                color: theme.hover
                                border.color: theme.border
                                Behavior on x { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
                            }
                            Row {
                                anchors.fill: parent
                                Repeater {
                                    model: filterSeg.opts
                                    Item {
                                        required property var modelData
                                        width: filterSeg.width / 4; height: filterSeg.height
                                        Text {
                                            anchors.centerIn: parent
                                            text: modelData[1]
                                            font.pixelSize: 11
                                            font.bold: page.filter === modelData[0]
                                            color: page.filter === modelData[0] ? theme.fg_bright : theme.fg_dim
                                            Behavior on color { ColorAnimation { duration: 180 } }
                                        }
                                        TapHandler { onTapped: page.filter = modelData[0] }
                                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                                    }
                                }
                            }
                        }

                        Rectangle {                          // search
                            Layout.fillWidth: true
                            Layout.preferredHeight: 30
                            radius: 8
                            color: theme.input
                            border.color: search.activeFocus ? theme.accent : theme.border
                            Behavior on border.color { ColorAnimation { duration: 140 } }
                            PermIcon { x: 9; anchors.verticalCenter: parent.verticalCenter; width: 14; height: 14; name: "search"; color: theme.fg_faint }
                            TextField {
                                id: search
                                objectName: "permissionsSearch"
                                anchors { fill: parent; leftMargin: 26; rightMargin: 6 }
                                background: null
                                placeholderText: "Search permissions"
                                font.pixelSize: 12
                                color: theme.fg
                                onTextChanged: page.query = text.trim()
                            }
                        }

                        FButton {
                            objectName: "permissionsClearUsage"
                            visible: Object.keys(page.usage).length > 0
                            text: "Clear log"
                            compact: true
                            onClicked: backend.clearPermissionUsage()
                        }
                        FButton {
                            objectName: "permissionsAllowAll"
                            text: "Allow all"
                            compact: true
                            enabled: page.allowed < page.total
                            onClicked: backend.setAllPermissions(true)
                        }
                        FButton {
                            objectName: "permissionsAllOff"
                            text: "All off"
                            compact: true
                            variant: "danger"
                            enabled: page.allowed > 0
                            onClicked: page.confirm.ask("Turn off every permission?",
                                "Friday will only be able to chat until you re-enable permissions here.",
                                () => backend.setAllPermissions(false))
                        }
                    }
                }
            }

            // == Groups ======================================================
            Repeater {
                id: groupRepeater
                model: page.groups
                delegate: Rectangle {
                    id: groupCard
                    required property var modelData
                    required property int index
                    readonly property int shownRows: page.visibleCount(modelData)
                    readonly property int groupOn: {
                        let n = 0
                        for (let i = 0; i < modelData.permissions.length; ++i)
                            if (page.isEffective(modelData.permissions[i].id)) n++
                        return n
                    }
                    objectName: "permGroup_" + modelData.id
                    Layout.fillWidth: true
                    visible: shownRows > 0
                    implicitHeight: groupCol.implicitHeight + 28
                    radius: 12
                    color: theme.panel
                    border.color: theme.border_soft
                    opacity: Math.min(1, Math.max(0, page.intro * 2.2 - index * 0.18))
                    transform: Translate { y: (1 - Math.min(1, Math.max(0, page.intro * 2.2 - groupCard.index * 0.18))) * 14 }

                    ColumnLayout {
                        id: groupCol
                        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14 }
                        spacing: 2

                        RowLayout {
                            Layout.fillWidth: true
                            Layout.leftMargin: 4
                            Layout.rightMargin: 4
                            Layout.bottomMargin: 6
                            Text {
                                text: groupCard.modelData.title.toUpperCase()
                                color: theme.fg_faint
                                font.pixelSize: 11
                                font.bold: true
                                font.letterSpacing: 1.1
                                Layout.fillWidth: true
                            }
                            Text {
                                text: groupCard.groupOn + " / " + groupCard.modelData.permissions.length
                                color: theme.fg_faint
                                font.pixelSize: 11
                            }
                        }

                        Repeater {
                            model: groupCard.modelData.permissions
                            delegate: PermissionRow {
                                required property var modelData
                                required property int index
                                perm: modelData
                                Layout.fillWidth: true
                                visible: page.matches(modelData)
                                showDivider: index > 0
                            }
                        }
                    }
                }
            }

            // nothing matched the search/filter
            Text {
                Layout.fillWidth: true
                Layout.topMargin: 30
                visible: page.shownTotal === 0
                horizontalAlignment: Text.AlignHCenter
                text: page.query.length ? "No matches"
                    : page.filter === "off" ? "All permissions allowed" : "No permissions in this filter"
                color: theme.fg_faint
                font.pixelSize: 12
            }
        }
    }

    JumpPills {
        anchors { right: parent.right; bottom: parent.bottom; rightMargin: 22; bottomMargin: 14 }
        flick: flick
        wheel: wheel
    }

    // -- one permission ------------------------------------------------------
    component PermissionRow: Item {
        id: row
        property var perm: ({})
        property bool showDivider: false
        readonly property bool on: page.isOn(perm.id)
        readonly property bool blocked: page.isBlocked(perm.id)
        readonly property bool effective: on && !blocked
        objectName: "perm_" + (perm.id || "")
        implicitHeight: rowLayout.implicitHeight + 20

        Rectangle { visible: row.showDivider; anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: 54 } height: 1; color: theme.border_soft }

        Rectangle {                                   // hover wash
            anchors { fill: parent; topMargin: 2; bottomMargin: 2 }
            radius: 9
            color: theme.hover
            opacity: rowHover.hovered && !row.blocked ? 0.55 : 0
            Behavior on opacity { NumberAnimation { duration: 140 } }
        }

        RowLayout {
            id: rowLayout
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 6; rightMargin: 8 }
            spacing: 12

            Rectangle {                               // icon tile
                Layout.preferredWidth: 36
                Layout.preferredHeight: 36
                Layout.alignment: Qt.AlignTop
                radius: 10
                color: row.effective ? Qt.rgba(theme.accent.r, theme.accent.g, theme.accent.b, 0.13) : theme.input
                border.color: row.effective ? Qt.rgba(theme.accent.r, theme.accent.g, theme.accent.b, 0.30) : theme.border_soft
                Behavior on color { ColorAnimation { duration: 220 } }
                Behavior on border.color { ColorAnimation { duration: 220 } }
                PermIcon {
                    anchors.centerIn: parent
                    width: 20; height: 20
                    name: row.perm.icon || ""
                    color: row.effective ? theme.accent : theme.fg_faint
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 3
                RowLayout {
                    spacing: 8
                    Text {
                        text: row.perm.title || ""
                        color: row.effective ? theme.fg_bright : theme.fg_dim
                        font.pixelSize: 13
                        font.bold: true
                        Behavior on color { ColorAnimation { duration: 200 } }
                    }
                    Rectangle {                       // "Sensitive" badge
                        visible: !!row.perm.sensitive
                        implicitWidth: badge.implicitWidth + 12
                        implicitHeight: 17
                        radius: 8.5
                        color: Qt.rgba(theme.warn.r, theme.warn.g, theme.warn.b, 0.12)
                        border.color: Qt.rgba(theme.warn.r, theme.warn.g, theme.warn.b, 0.40)
                        Text { id: badge; anchors.centerIn: parent; text: "Sensitive"; color: theme.warn; font.pixelSize: 10; font.bold: true }
                    }
                }
                Text {
                    Layout.fillWidth: true
                    text: row.perm.description || ""
                    color: theme.fg_dim
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }
                Text {                                // what Friday actually used
                    objectName: "permUsage_" + (row.perm.id || "")
                    readonly property var u: page.usage[row.perm.id]
                    visible: !!(u && u.count)
                    Layout.fillWidth: true
                    text: page.usageText(row.perm.id)
                    color: theme.accent
                    font.pixelSize: 10
                    elide: Text.ElideRight
                }
                // what changes while it's off (or why it can't be on)
                Item {
                    Layout.fillWidth: true
                    readonly property bool show: !row.effective
                    Layout.preferredHeight: show ? note.implicitHeight + 3 : 0
                    clip: true
                    Behavior on Layout.preferredHeight { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                    Text {
                        id: note
                        y: 3
                        width: parent.width
                        text: row.blocked ? "Needs \u201c" + row.perm.requiresTitle + "\u201d to be on."
                                               : (row.perm.offNote || "")
                        color: row.blocked ? theme.fg_faint : theme.warn
                        font.pixelSize: 11
                        font.italic: true
                        wrapMode: Text.WordWrap
                        opacity: parent.show ? 1 : 0
                        Behavior on opacity { NumberAnimation { duration: 200 } }
                    }
                }
            }

            FSwitch {
                id: sw
                objectName: "permSwitch_" + (row.perm.id || "")
                Layout.alignment: Qt.AlignVCenter
                checked: row.on
                enabled: !row.blocked
                // keep the binding to the backend: report the flip, let the
                // saved value come back through permissionStates
                onToggled: { const want = checked; checked = Qt.binding(() => row.on); backend.setPermission(row.perm.id, want) }
            }
        }

        HoverHandler { id: rowHover; cursorShape: row.blocked ? Qt.ArrowCursor : Qt.PointingHandCursor }
        TapHandler {
            enabled: !row.blocked
            onTapped: backend.setPermission(row.perm.id, !row.on)
        }
    }
}
