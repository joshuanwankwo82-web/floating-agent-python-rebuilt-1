import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Dialogs

// "Skills": Friday's Agent Skills Installer & Manager.
// Install from `npx skills add ...`, GitHub URL / owner/repo, local folder,
// .zip archive, or standalone SKILL.md / .md file. Enabled skills are saved in
// Friday's persistent skill library and automatically read when Friday builds.
Item {
    id: page
    objectName: "skillsPage"
    required property ConfirmDialog confirm

    readonly property int contentWidth: Math.min(width - 36, 1100)
    readonly property color accentC: theme.accent
    readonly property color okC: theme.success
    readonly property color warnC: theme.warn
    readonly property color errC: theme.danger

    function triggerInstall() {
        if (backend.skillBusy) return
        const src = sourceField.text.trim()
        const cat = installCatCombo.currentText || "Auto-detect"
        const sname = skillNameField.text.trim()
        backend.installSkill(src, cat, sname)
    }

    component SkillSpinner: Item {
        id: sp
        property int size: 16
        property color tint: theme.warn
        property bool active: true
        implicitWidth: size
        implicitHeight: size
        width: size
        height: size

        Rectangle {
            anchors.centerIn: parent
            width: sp.size + 6
            height: sp.size + 6
            radius: (sp.size + 6) / 2
            color: Qt.rgba(sp.tint.r, sp.tint.g, sp.tint.b, 0.16)
            SequentialAnimation on scale {
                running: sp.active && sp.visible
                loops: Animation.Infinite
                NumberAnimation { from: 0.88; to: 1.18; duration: 700; easing.type: Easing.InOutSine }
                NumberAnimation { from: 1.18; to: 0.88; duration: 700; easing.type: Easing.InOutSine }
            }
        }

        Item {
            anchors.fill: parent
            RotationAnimation on rotation {
                running: sp.active && sp.visible
                from: 0; to: 360; duration: 850
                loops: Animation.Infinite
            }
            Repeater {
                model: 8
                Rectangle {
                    required property int index
                    width: Math.max(1.8, sp.size * 0.12)
                    height: Math.max(3.6, sp.size * 0.27)
                    radius: width / 2
                    x: sp.size / 2 - width / 2 + (sp.size * 0.34) * Math.sin(index * Math.PI / 4)
                    y: sp.size / 2 - height / 2 - (sp.size * 0.34) * Math.cos(index * Math.PI / 4)
                    rotation: index * 45
                    color: sp.tint
                    opacity: 0.22 + 0.78 * index / 7
                }
            }
        }
    }

    FolderDialog {
        id: folderPicker
        title: "Select an Agent Skill folder"
        onAccepted: {
            sourceField.text = backend.localPath(selectedFolder.toString())
        }
    }

    FileDialog {
        id: filePicker
        title: "Select a SKILL.md, .md, or .zip skill package"
        nameFilters: [
            "Agent Skills (SKILL.md *.md *.zip)",
            "Markdown files (*.md)",
            "ZIP archives (*.zip)",
            "All files (*)"
        ]
        onAccepted: {
            sourceField.text = backend.localPath(selectedFile.toString())
        }
    }

    // -- Top installer card + filter bar -------------------------------------
    Column {
        id: topSection
        anchors {
            top: parent.top
            topMargin: 8
            horizontalCenter: parent.horizontalCenter
        }
        width: page.contentWidth
        spacing: 10

        Rectangle {
            id: installerCard
            objectName: "skillsInstallerCard"
            width: parent.width
            implicitHeight: installerCol.implicitHeight + 24
            radius: 10
            color: theme.panel
            border.color: backend.skillBusy ? theme.warn : theme.border_soft
            Behavior on border.color { ColorAnimation { duration: 200 } }

            ColumnLayout {
                id: installerCol
                anchors {
                    fill: parent
                    margins: 12
                }
                spacing: 9

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    Rectangle {
                        radius: 9
                        color: theme.input
                        border.color: theme.border_soft
                        implicitHeight: 22
                        implicitWidth: countsRow.implicitWidth + 18
                        Row {
                            id: countsRow
                            anchors.centerIn: parent
                            spacing: 6
                            Rectangle {
                                width: 6; height: 6; radius: 3
                                anchors.verticalCenter: parent.verticalCenter
                                color: backend.skillsEnabledCount > 0 ? theme.success : theme.fg_faint
                            }
                            Text {
                                id: countsLabel
                                objectName: "skillsCountsSummary"
                                anchors.verticalCenter: parent.verticalCenter
                                text: backend.skillsEnabledCount + " active \u00b7 "
                                      + backend.skillsInstalledCount + " installed \u00b7 "
                                      + backend.skillsBuiltinCount + " built-in"
                                color: theme.fg_dim
                                font.pixelSize: 11
                            }
                        }
                    }

                    Item { Layout.fillWidth: true }

                    FButton {
                        objectName: "openSkillsStoreBtn"
                        text: "Store"
                        compact: true
                        onClicked: backend.openSkillFolder(backend.skillsStorePath)
                    }

                    FButton {
                        objectName: "updateAllSkillsBtn"
                        visible: backend.skillsInstalledCount > 0
                        text: backend.installingSkill && backend.skillPhase !== "" ? "Syncing\u2026" : "Sync all"
                        compact: true
                        spinning: backend.installingSkill && sourceField.text.trim().length === 0
                        enabled: backend.skillsInstalledCount > 0 && !backend.skillBusy
                        onClicked: backend.updateAllSkills()
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    FField {
                        id: sourceField
                        objectName: "skillSourceInput"
                        Layout.fillWidth: true
                        enabled: !backend.skillBusy
                        placeholderText: "npx skills add <url> --skill \"<name>\", owner/repo, or path"
                        onAccepted: page.triggerInstall()
                    }

                    FField {
                        id: skillNameField
                        objectName: "skillNameFilterInput"
                        Layout.preferredWidth: 145
                        enabled: !backend.skillBusy
                        placeholderText: "--skill (optional)"
                        onAccepted: page.triggerInstall()
                    }

                    FCombo {
                        id: installCatCombo
                        objectName: "skillCategoryCombo"
                        Layout.preferredWidth: 132
                        enabled: !backend.skillBusy
                        model: backend.skillInstallCategories
                    }

                    FButton {
                        objectName: "browseSkillFolderBtn"
                        text: "Folder\u2026"
                        compact: true
                        enabled: !backend.skillBusy
                        onClicked: folderPicker.open()
                    }

                    FButton {
                        objectName: "browseSkillFileBtn"
                        text: "File\u2026"
                        compact: true
                        enabled: !backend.skillBusy
                        onClicked: filePicker.open()
                    }

                    FButton {
                        id: installBtn
                        objectName: "installSkillBtn"
                        text: backend.installingSkill ? "Installing\u2026" : "+ Install"
                        variant: "primary"
                        spinning: backend.installingSkill
                        enabled: !backend.skillBusy && sourceField.text.trim().length > 0
                        onClicked: page.triggerInstall()
                    }

                    FButton {
                        id: cancelBtn
                        objectName: "cancelInstallBtn"
                        visible: backend.skillBusy
                        text: "Cancel"
                        variant: "danger"
                        onClicked: backend.cancelSkillInstall()
                    }
                }

                // -- Interactive Live Progress & Telemetry Card --------------
                Rectangle {
                    id: statusBanner
                    objectName: "skillStatusBanner"
                    readonly property bool shown: backend.skillBusy || backend.skillStatus.length > 0
                    visible: shown
                    opacity: shown ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 180 } }
                    Layout.fillWidth: true
                    implicitHeight: progressCol.implicitHeight + 18
                    radius: 8
                    color: backend.skillStatusIsError
                           ? Qt.rgba(page.errC.r, page.errC.g, page.errC.b, 0.10)
                           : backend.skillBusy
                           ? Qt.rgba(page.warnC.r, page.warnC.g, page.warnC.b, 0.09)
                           : Qt.rgba(page.okC.r, page.okC.g, page.okC.b, 0.10)
                    border.width: 1
                    border.color: backend.skillStatusIsError ? theme.danger
                                : backend.skillBusy ? theme.warn
                                : theme.success
                    Behavior on border.color { ColorAnimation { duration: 180 } }

                    ColumnLayout {
                        id: progressCol
                        anchors {
                            fill: parent
                            margins: 9
                        }
                        spacing: 7

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 9

                            // Animated state icon: orbital spinner while active, spring badge when done/error
                            Item {
                                Layout.preferredWidth: 20
                                Layout.preferredHeight: 20

                                SkillSpinner {
                                    id: activeSpinner
                                    objectName: "skillInstallSpinner"
                                    anchors.centerIn: parent
                                    size: 16
                                    tint: page.warnC
                                    visible: backend.skillBusy
                                    active: backend.skillBusy
                                }

                                Rectangle {
                                    id: doneBadge
                                    objectName: "skillDoneBadge"
                                    visible: !backend.skillBusy
                                    anchors.centerIn: parent
                                    width: 18; height: 18; radius: 9
                                    color: backend.skillStatusIsError
                                           ? Qt.rgba(page.errC.r, page.errC.g, page.errC.b, 0.22)
                                           : Qt.rgba(page.okC.r, page.okC.g, page.okC.b, 0.24)
                                    border.color: backend.skillStatusIsError ? theme.danger : theme.success
                                    Text {
                                        anchors.centerIn: parent
                                        text: backend.skillStatusIsError ? "!"
                                            : (backend.skillPhase === "cancelled" ? "\u2013" : "\u2713")
                                        font.pixelSize: 11
                                        font.bold: true
                                        color: backend.skillStatusIsError ? theme.danger : theme.success
                                    }
                                }
                            }

                            Text {
                                id: statusText
                                objectName: "skillStatusText"
                                Layout.fillWidth: true
                                text: backend.skillStatus
                                wrapMode: Text.WordWrap
                                font.pixelSize: 11
                                font.bold: backend.skillBusy
                                color: backend.skillStatusIsError ? theme.danger
                                     : (backend.skillBusy ? theme.fg_bright : theme.success)
                            }

                            // Live throughput / file counter + elapsed stopwatch pill
                            Rectangle {
                                id: telemetryPill
                                objectName: "skillTelemetryPill"
                                readonly property string teleText: {
                                    const d = backend.skillProgressDetail
                                    const e = backend.skillElapsedText
                                    if (backend.skillBusy) {
                                        if (d.length > 0 && e.length > 0) return d + " \u00b7 " + e
                                        return d.length > 0 ? d : e
                                    }
                                    return d
                                }
                                visible: teleText.length > 0
                                radius: 7
                                color: theme.editor
                                border.color: theme.border_soft
                                implicitHeight: 20
                                implicitWidth: teleLabel.implicitWidth + 14
                                Text {
                                    id: teleLabel
                                    anchors.centerIn: parent
                                    text: telemetryPill.teleText
                                    color: theme.fg_dim
                                    font.pixelSize: 10
                                }
                            }

                            // Percentage readout when determinate progress is available
                            Text {
                                visible: backend.skillBusy && backend.skillProgress >= 0
                                text: Math.round(Math.max(0, Math.min(1, backend.skillProgress)) * 100) + "%"
                                color: theme.warn
                                font.pixelSize: 10
                                font.bold: true
                            }

                            // Dismiss button once completed or errored
                            Rectangle {
                                objectName: "dismissSkillStatusBtn"
                                visible: !backend.skillBusy
                                width: 20; height: 20; radius: 5
                                color: dismissHover.hovered ? theme.hover : "transparent"
                                Text {
                                    anchors.centerIn: parent
                                    text: "\u2715"
                                    color: theme.fg_dim
                                    font.pixelSize: 10
                                }
                                HoverHandler { id: dismissHover; cursorShape: Qt.PointingHandCursor }
                                TapHandler { onTapped: backend.clearSkillStatus() }
                            }
                        }

                        // GPU-animated progress track (indeterminate shimmer -> smooth determinate bar)
                        Rectangle {
                            id: progressTrack
                            objectName: "skillProgressBarTrack"
                            visible: backend.skillBusy
                            Layout.fillWidth: true
                            height: 5
                            radius: 2.5
                            color: theme.editor
                            clip: true

                            // Determinate fill bar (when Content-Length is known or during file extraction)
                            Rectangle {
                                id: detBar
                                objectName: "skillDeterminateBar"
                                visible: backend.skillProgress >= 0
                                x: 0; y: 0; height: parent.height
                                radius: parent.radius
                                width: parent.width * Math.max(0.04, Math.min(1.0, backend.skillProgress))
                                color: theme.warn
                                Behavior on width { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
                            }

                            // Indeterminate gliding shimmer bar (while streaming GitHub chunked zip)
                            Rectangle {
                                id: indetBar
                                objectName: "skillIndeterminateBar"
                                visible: backend.skillBusy && backend.skillProgress < 0
                                property real travel: 0
                                y: 0; height: parent.height
                                width: Math.max(64, parent.width * 0.28)
                                radius: parent.radius
                                x: (parent.width - width) * travel
                                color: theme.warn

                                SequentialAnimation on travel {
                                    running: indetBar.visible && page.visible
                                    loops: Animation.Infinite
                                    NumberAnimation { from: 0.0; to: 1.0; duration: 760; easing.type: Easing.InOutSine }
                                    NumberAnimation { from: 1.0; to: 0.0; duration: 760; easing.type: Easing.InOutSine }
                                }
                            }
                        }

                        // 4-stage interactive pipeline indicator (Connect -> Download -> Unpack -> Activate)
                        RowLayout {
                            id: stageRow
                            objectName: "skillStageRow"
                            visible: backend.skillBusy
                            Layout.fillWidth: true
                            spacing: 6

                            Repeater {
                                model: [
                                    { idx: 0, title: "Connect" },
                                    { idx: 1, title: "Download" },
                                    { idx: 2, title: "Unpack" },
                                    { idx: 3, title: "Activate" }
                                ]
                                delegate: Rectangle {
                                    id: stg
                                    required property var modelData
                                    required property int index
                                    readonly property bool passed: backend.skillStepIndex > modelData.idx
                                    readonly property bool current: backend.skillStepIndex === modelData.idx
                                    Layout.fillWidth: true
                                    implicitHeight: 20
                                    radius: 5
                                    color: current ? Qt.rgba(page.warnC.r, page.warnC.g, page.warnC.b, 0.18)
                                         : passed ? Qt.rgba(page.okC.r, page.okC.g, page.okC.b, 0.14)
                                         : theme.editor
                                    border.color: current ? theme.warn : (passed ? theme.success : theme.border_soft)
                                    Behavior on color { ColorAnimation { duration: 160 } }

                                    Row {
                                        anchors.centerIn: parent
                                        spacing: 5

                                        Rectangle {
                                            visible: !stg.passed
                                            width: 6; height: 6; radius: 3
                                            anchors.verticalCenter: parent.verticalCenter
                                            color: stg.current ? theme.warn : theme.fg_faint
                                            SequentialAnimation on opacity {
                                                running: stg.current && stg.visible
                                                loops: Animation.Infinite
                                                NumberAnimation { from: 1.0; to: 0.3; duration: 420 }
                                                NumberAnimation { from: 0.3; to: 1.0; duration: 420 }
                                            }
                                        }

                                        Text {
                                            visible: stg.passed
                                            text: "\u2713"
                                            font.pixelSize: 10
                                            font.bold: true
                                            color: theme.success
                                            anchors.verticalCenter: parent.verticalCenter
                                        }

                                        Text {
                                            text: (stg.modelData.idx + 1) + ". " + stg.modelData.title
                                            font.pixelSize: 10
                                            font.bold: stg.current
                                            color: stg.current ? theme.fg_bright
                                                 : (stg.passed ? theme.success : theme.fg_faint)
                                            anchors.verticalCenter: parent.verticalCenter
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        // -- Category filter strip + search ----------------------------------
        RowLayout {
            width: parent.width
            spacing: 8

            Rectangle {
                id: filterTrack
                Layout.fillWidth: true
                implicitHeight: 30
                radius: 8
                color: theme.panel
                border.color: theme.border_soft
                clip: true

                Row {
                    id: filterRow
                    anchors {
                        verticalCenter: parent.verticalCenter
                        left: parent.left
                        leftMargin: 4
                    }
                    spacing: 2

                    Repeater {
                        model: backend.skillCategories
                        delegate: Rectangle {
                            id: filterTab
                            required property var modelData
                            required property int index
                            readonly property bool active: backend.skillFilter === modelData.id
                            objectName: "skillFilterTab_" + modelData.id
                            height: 22
                            width: tabLbl.implicitWidth + 16
                            radius: 6
                            color: active ? theme.accent_hover : (tabHover.hovered ? theme.hover : "transparent")
                            border.color: active ? theme.border : "transparent"
                            Behavior on color { ColorAnimation { duration: 140 } }

                            Text {
                                id: tabLbl
                                anchors.centerIn: parent
                                text: filterTab.modelData.label
                                font.pixelSize: 11
                                font.bold: filterTab.active
                                color: filterTab.active ? theme.fg_bright : theme.fg_dim
                            }
                            HoverHandler { id: tabHover; cursorShape: Qt.PointingHandCursor }
                            TapHandler { onTapped: backend.setSkillFilter(filterTab.modelData.id) }
                        }
                    }
                }
            }

            FField {
                id: searchBox
                objectName: "skillSearchInput"
                Layout.preferredWidth: 210
                placeholderText: "Filter skills\u2026"
                onTextChanged: backend.setSkillSearch(text)
            }
        }
    }

    // -- Skills list ---------------------------------------------------------
    ListView {
        id: list
        objectName: "skillsList"
        anchors {
            top: topSection.bottom
            topMargin: 8
            bottom: parent.bottom
            bottomMargin: 8
            horizontalCenter: parent.horizontalCenter
        }
        width: page.contentWidth
        clip: true
        spacing: 8
        model: backend.skills
        boundsBehavior: Flickable.StopAtBounds
        reuseItems: false
        cacheBuffer: 600

        SmoothWheel { id: wheel; flick: list }
        ScrollIndicator.vertical: ScrollIndicator {}

        footer: Item { width: 1; height: 34 }

        delegate: Rectangle {
            id: card
            required property int index
            required property string skillId
            required property string name
            required property string description
            required property string category
            required property string categoryLabel
            required property bool skillEnabled
            required property bool builtin
            required property bool updatable
            required property bool updating
            required property string sourceType
            required property string source
            required property string sourceDisplay
            required property string skillPath
            required property int filesCount
            required property string badgesText

            objectName: "skillCard_" + skillId
            width: list.width
            implicitHeight: cardCol.implicitHeight + 22
            radius: 10
            color: cardHover.hovered ? theme.hover : theme.panel
            border.color: card.updating ? theme.warn : (skillEnabled ? theme.border : theme.border_soft)
            opacity: skillEnabled || builtin ? 1.0 : 0.72
            Behavior on color { ColorAnimation { duration: 130 } }
            Behavior on border.color { ColorAnimation { duration: 180 } }
            Behavior on opacity { NumberAnimation { duration: 150 } }
            HoverHandler { id: cardHover }

            // Left status bar (pulses warm amber while updating)
            Rectangle {
                id: leftBar
                width: 3
                radius: 2
                anchors {
                    left: parent.left
                    top: parent.top
                    bottom: parent.bottom
                    margins: 8
                }
                color: card.updating ? theme.warn
                     : (card.builtin ? theme.accent : (card.skillEnabled ? theme.success : theme.border))
                SequentialAnimation on opacity {
                    running: card.updating && card.visible
                    loops: Animation.Infinite
                    NumberAnimation { from: 1.0; to: 0.35; duration: 480 }
                    NumberAnimation { from: 0.35; to: 1.0; duration: 480 }
                }
            }

            ColumnLayout {
                id: cardCol
                anchors {
                    left: parent.left
                    leftMargin: 18
                    right: parent.right
                    rightMargin: 12
                    top: parent.top
                    topMargin: 11
                }
                spacing: 6

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Text {
                        text: card.name
                        color: theme.fg_bright
                        font.pixelSize: 13
                        font.bold: true
                        elide: Text.ElideRight
                        Layout.maximumWidth: Math.max(180, card.width * 0.42)
                    }

                    // Built-in category pill vs editable category combo for installed skills
                    Rectangle {
                        visible: card.builtin
                        radius: 6
                        color: theme.input
                        border.color: theme.border_soft
                        implicitHeight: 20
                        implicitWidth: builtinCatTxt.implicitWidth + 14
                        Text {
                            id: builtinCatTxt
                            anchors.centerIn: parent
                            text: card.categoryLabel
                            color: theme.fg_dim
                            font.pixelSize: 10
                        }
                    }

                    FCombo {
                        id: rowCatCombo
                        objectName: "skillCatCombo_" + card.skillId
                        visible: !card.builtin
                        implicitHeight: 24
                        font.pixelSize: 11
                        Layout.preferredWidth: 116
                        model: backend.skillCategoryChoices
                        currentIndex: {
                            const idx = backend.skillCategoryChoices.indexOf(card.categoryLabel)
                            return idx >= 0 ? idx : 0
                        }
                        onActivated: (idx) => {
                            const chosen = backend.skillCategoryChoices[idx]
                            if (chosen && chosen !== card.categoryLabel) {
                                backend.setSkillCategory(card.skillId, chosen)
                            }
                        }
                    }

                    Rectangle {
                        visible: card.badgesText.length > 0
                        radius: 6
                        color: theme.editor
                        border.color: theme.border_soft
                        implicitHeight: 20
                        implicitWidth: badgeLbl.implicitWidth + 14
                        Text {
                            id: badgeLbl
                            anchors.centerIn: parent
                            text: card.badgesText
                            color: theme.fg_faint
                            font.pixelSize: 10
                        }
                    }

                    Item { Layout.fillWidth: true }

                    // Built-in badge
                    Rectangle {
                        visible: card.builtin
                        implicitWidth: builtinBadgeRow.implicitWidth + 14
                        implicitHeight: 20
                        radius: 10
                        color: Qt.rgba(page.okC.r, page.okC.g, page.okC.b, 0.12)
                        border.color: Qt.rgba(page.okC.r, page.okC.g, page.okC.b, 0.35)
                        Row {
                            id: builtinBadgeRow
                            anchors.centerIn: parent
                            spacing: 5
                            Rectangle { width: 6; height: 6; radius: 3; color: theme.success; anchors.verticalCenter: parent.verticalCenter }
                            Text { text: "Core"; color: theme.success; font.pixelSize: 10; font.bold: true; anchors.verticalCenter: parent.verticalCenter }
                        }
                    }

                    // User-installed controls
                    RowLayout {
                        visible: !card.builtin
                        spacing: 6

                        FSwitch {
                            id: enableSwitch
                            objectName: "skillSwitch_" + card.skillId
                            checked: card.skillEnabled
                            enabled: !card.updating
                            onToggled: {
                                const want = checked
                                checked = Qt.binding(() => card.skillEnabled)
                                backend.setSkillEnabled(card.skillId, want)
                            }
                        }

                        FButton {
                            objectName: "skillUpdateBtn_" + card.skillId
                            visible: card.updatable
                            compact: true
                            spinning: card.updating
                            text: card.updating ? "Syncing\u2026" : "Sync"
                            enabled: !card.updating && !backend.skillBusy
                            onClicked: backend.updateSkill(card.skillId)
                        }

                        FButton {
                            objectName: "skillFolderBtn_" + card.skillId
                            compact: true
                            text: "Folder"
                            onClicked: backend.openSkillFolder(card.skillPath)
                        }

                        FButton {
                            objectName: "skillRemoveBtn_" + card.skillId
                            compact: true
                            variant: "danger"
                            text: "\u2715"
                            enabled: !card.updating
                            onClicked: {
                                const sid = card.skillId
                                const sname = card.name
                                page.confirm.ask(
                                    "Remove skill?",
                                    "Uninstall '" + sname + "' from Friday's skill library?",
                                    function() { backend.removeSkill(sid) }
                                )
                            }
                        }
                    }
                }

                Text {
                    visible: card.description.length > 0
                    Layout.fillWidth: true
                    text: card.description
                    color: theme.fg_dim
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                    maximumLineCount: 2
                    elide: Text.ElideRight
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    Text {
                        text: card.sourceDisplay
                        color: theme.fg_faint
                        font.pixelSize: 10
                        elide: Text.ElideMiddle
                        Layout.fillWidth: true
                    }

                    Text {
                        visible: !card.builtin
                        text: card.filesCount + (card.filesCount === 1 ? " file" : " files")
                        color: theme.fg_faint
                        font.pixelSize: 10
                    }
                }
            }
        }
    }

    // Empty state when a category filter or search query has no skills yet
    Column {
        objectName: "skillsEmptyState"
        visible: backend.skillsVisibleCount === 0
        anchors.centerIn: list
        width: Math.min(460, page.contentWidth - 40)
        spacing: 6

        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: backend.skillsInstalledCount === 0 && backend.skillFilter === "installed"
                  ? "No external skills installed"
                  : "No matching skills"
            color: theme.fg_dim
            font.pixelSize: 12
        }
    }

    JumpPills {
        anchors {
            right: list.right
            bottom: list.bottom
            margins: 10
        }
        flick: list
        wheel: wheel
    }
}
