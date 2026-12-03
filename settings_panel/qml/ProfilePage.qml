import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Dialogs
import QtQuick.Effects

// "Profile": who the user is -- the first page Settings opens on.
// Layout: a header card with the photo on top (live name, handles and a
// completeness meter), then one card per section, and a Save bar pinned
// to the bottom so it is always in reach. Same fields, same
// backend.saveProfile() keys, same encrypted store as before.
Item {
    id: page
    required property ConfirmDialog confirm
    property var profile: ({})

    readonly property int contentWidth: Math.min(width - 36, 1100)
    readonly property bool wide: contentWidth >= 640

    // -- profile completeness (7 items) -----------------------------------
    property int linksFilled: 0
    readonly property var completion: [
        nameF.text.trim().length > 0,
        devF.text.trim().length > 0,
        bioF.text.trim().length > 0,
        interestsF.text.trim().length > 0,
        goalsF.text.trim().length > 0,
        photoF.text.trim().length > 0,
        linksFilled > 0
    ]
    readonly property int completeCount: completion.filter(x => x).length
    readonly property int completePercent: Math.round(100 * completeCount / completion.length)

    readonly property string initials: {
        const words = nameF.text.trim().split(/\s+/).filter(w => w.length)
        if (!words.length) return ""
        const first = words[0][0], last = words.length > 1 ? words[words.length - 1][0] : ""
        return (first + last).toUpperCase()
    }
    readonly property string handlesText: devF.text.split(",")
        .map(s => s.trim()).filter(s => s.length)
        .map(s => s[0] === "@" ? s : "@" + s).join("  \u00b7  ")

    function countLinks() {
        let n = 0
        for (let i = 0; i < linkRepeater.count; ++i) {
            const item = linkRepeater.itemAt(i)
            if (item && item.field.text.trim().length) n++
        }
        linksFilled = n
    }

    function load() {
        profile = backend.loadProfile()
        nameF.text = profile.name || ""
        devF.text = profile.dev_names || ""
        bioF.text = profile.bio || ""
        interestsF.text = profile.interests || ""
        goalsF.text = profile.goals || ""
        photoF.text = profile.photo || ""
        const links = profile.links || {}
        for (let i = 0; i < linkRepeater.count; ++i) {
            const item = linkRepeater.itemAt(i)
            item.field.text = links[item.linkKey] || ""
        }
        appsF.text = (profile.connected_apps || []).join(", ")
        emails.clear(); (profile.emails || []).forEach(r => emails.append({address: r.address || "", password: r.password || ""}))
        authors.clear(); (profile.github_authors || []).forEach(r => authors.append({username: r.username || "", email: r.email || "", token: r.token || ""}))
        creds.clear(); (profile.credentials || []).forEach(r => creds.append({site: r.site || "", email: r.email || "", username: r.username || "", password: r.password || ""}))
        refreshPhoto()
        countLinks()
    }

    function refreshPhoto() { avatar.source = backend.photoUrl(photoF.text) }
    function clearPhoto() { photoF.text = ""; refreshPhoto() }

    function collect() {
        const links = {}
        for (let i = 0; i < linkRepeater.count; ++i) {
            const item = linkRepeater.itemAt(i)
            links[item.linkKey] = item.field.text
        }
        const listOf = (m, keys) => {
            const out = []
            for (let i = 0; i < m.count; ++i) {
                const r = m.get(i), o = {}
                keys.forEach(k => o[k] = r[k])
                out.push(o)
            }
            return out
        }
        return {
            name: nameF.text, dev_names: devF.text, bio: bioF.text,
            interests: interestsF.text, goals: goalsF.text, photo: photoF.text,
            links: links, connected_apps: appsF.text,
            emails: listOf(emails, ["address", "password"]),
            github_authors: listOf(authors, ["username", "email", "token"]),
            credentials: listOf(creds, ["site", "email", "username", "password"])
        }
    }

    function save() {
        saveStatus.text = backend.saveProfile(page.collect())
        statusFade.restart()
    }

    Component.onCompleted: load()

    // Friday changed the profile while this page is open (a web login he
    // saved, or a field he updated for you): bring his change in without
    // touching anything you've edited here and not saved yet.
    function refreshFromVault(site) {
        const old = profile || {}
        const fresh = backend.loadProfile()
        const same = (field, key) => { if (field.text === (old[key] || "")) field.text = fresh[key] || "" }
        same(nameF, "name"); same(devF, "dev_names"); same(bioF, "bio")
        same(interestsF, "interests"); same(goalsF, "goals"); same(photoF, "photo")
        const oldLinks = old.links || {}, newLinks = fresh.links || {}
        for (let i = 0; i < linkRepeater.count; ++i) {
            const item = linkRepeater.itemAt(i)
            if (item.field.text === (oldLinks[item.linkKey] || "")) item.field.text = newLinks[item.linkKey] || ""
        }
        if (appsF.text === (old.connected_apps || []).join(", ")) appsF.text = (fresh.connected_apps || []).join(", ")
        const oldSites = {}
        ;(old.credentials || []).forEach(r => oldSites[String(r.site || "").toLowerCase()] = r)
        const want = String(site || "").toLowerCase()
        ;(fresh.credentials || []).forEach(r => {
            const key = String(r.site || "").toLowerCase()
            let found = -1
            for (let i = 0; i < creds.count; ++i)
                if (String(creds.get(i).site).toLowerCase() === key) { found = i; break }
            const row = {site: r.site || "", email: r.email || "", username: r.username || "", password: r.password || ""}
            if (found < 0 && !(key in oldSites)) creds.append(row)          // new (not one you removed)
            else if (found >= 0 && key === want) creds.set(found, row)       // the one Friday just saved
        })
        profile = fresh
        refreshPhoto()
        countLinks()
        saveStatus.text = want ? "Friday saved a login for " + site + " to Web passwords."
                               : "Friday updated your profile."
        statusFade.restart()
    }

    Connections {
        target: backend
        function onProfileChanged(site) { page.refreshFromVault(site) }
    }

    ListModel { id: emails }
    ListModel { id: authors }
    ListModel { id: creds }

    FileDialog {
        id: photoPicker
        title: "Pick your profile photo"
        nameFilters: ["Images (*.png *.jpg *.jpeg *.webp *.gif)"]
        onAccepted: { photoF.text = backend.localPath(selectedFile.toString()); page.refreshPhoto() }
    }

    Shortcut {
        sequences: [StandardKey.Save]
        enabled: page.enabled && page.visible
        onActivated: page.save()
    }

    Flickable {
        id: flick
        objectName: "profileFlick"
        anchors { top: parent.top; bottom: saveBar.top; horizontalCenter: parent.horizontalCenter }
        width: page.contentWidth
        contentHeight: col.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        SmoothWheel { id: wheel; flick: flick }
        EdgeAutoScroll { objectName: "profileEdgeScroll"; flick: flick }
        ScrollIndicator.vertical: ScrollIndicator {}

        ColumnLayout {
            id: col
            width: flick.width
            spacing: 12

            // == Header: photo on top =====================================
            Card {
                id: headerCard
                objectName: "profileHeader"
                Layout.topMargin: 6
                padding: 20

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 20

                    // Round avatar with an accent ring; click to pick a photo.
                    Item {
                        id: avatarBox
                        objectName: "profileAvatar"
                        Layout.preferredWidth: 112
                        Layout.preferredHeight: 112
                        Layout.alignment: Qt.AlignTop

                        Rectangle {          // accent ring
                            anchors.fill: parent
                            radius: width / 2
                            color: "transparent"
                            border.width: 3
                            border.color: avatarHover.hovered ? theme.fg_bright : theme.accent
                            Behavior on border.color { ColorAnimation { duration: 160 } }
                        }
                        Rectangle {          // face: initials / "+" behind the photo
                            id: face
                            anchors { fill: parent; margins: 6 }
                            radius: width / 2
                            color: theme.input
                            border.color: theme.border
                            Text {
                                anchors.centerIn: parent
                                visible: avatar.status !== Image.Ready
                                text: page.initials.length ? page.initials : "+"
                                color: page.initials.length ? theme.fg_bright : theme.fg_faint
                                font.pixelSize: page.initials.length ? 34 : 40
                                font.bold: true
                            }
                        }
                        Image {
                            id: avatar
                            objectName: "profilePhoto"
                            readonly property bool roundCrop: GraphicsInfo.api !== GraphicsInfo.Software
                            anchors.fill: face
                            // software renderer: no mask, so keep the square photo
                            // inside the circle instead of spilling over the ring
                            anchors.margins: roundCrop ? 0 : Math.round(face.width * 0.1464) + 2
                            fillMode: Image.PreserveAspectCrop
                            asynchronous: true
                            sourceSize: Qt.size(224, 224)
                            opacity: status === Image.Ready ? 1 : 0
                            scale: status === Image.Ready ? 1 : 0.9
                            Behavior on opacity { NumberAnimation { duration: 260 } }
                            Behavior on scale { NumberAnimation { duration: 320; easing.type: Easing.OutBack } }
                            // Round crop on GPU backends; the software renderer
                            // has no shaders, so there the photo stays square.
                            layer.enabled: roundCrop
                            layer.effect: MultiEffect {
                                maskEnabled: true
                                maskSource: avatarMask
                                maskThresholdMin: 0.5
                                maskSpreadAtMin: 1.0
                            }
                        }
                        Item {
                            id: avatarMask
                            anchors.fill: face
                            layer.enabled: true
                            visible: false
                            Rectangle { anchors.fill: parent; radius: width / 2; color: "black" }
                        }
                        Rectangle {          // hover veil
                            anchors.fill: face
                            radius: width / 2
                            color: "#000000"
                            opacity: avatarHover.hovered ? 0.35 : 0
                            Behavior on opacity { NumberAnimation { duration: 160 } }
                            Text {
                                anchors.centerIn: parent
                                text: avatar.status === Image.Ready ? "Change" : "Upload"
                                color: "#ffffff"
                                font.pixelSize: 12
                                font.bold: true
                            }
                        }
                        Rectangle {          // edit badge
                            width: 30; height: 30; radius: 15
                            anchors { right: parent.right; bottom: parent.bottom; rightMargin: 2; bottomMargin: 2 }
                            color: theme.accent
                            border.width: 3
                            border.color: theme.panel
                            Text { anchors.centerIn: parent; text: "\u270E"; color: theme.editor; font.pixelSize: 13; font.bold: true }
                        }
                        HoverHandler { id: avatarHover; cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: photoPicker.open() }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.alignment: Qt.AlignTop
                        spacing: 4

                        Text {
                            objectName: "profileHeaderName"
                            Layout.fillWidth: true
                            text: nameF.text.trim().length ? nameF.text.trim() : "Your name"
                            color: nameF.text.trim().length ? theme.fg_bright : theme.fg_faint
                            font.pixelSize: 22
                            font.bold: true
                            elide: Text.ElideRight
                        }
                        Text {
                            objectName: "profileHeaderHandles"
                            Layout.fillWidth: true
                            text: page.handlesText.length ? page.handlesText : "No handles set"
                            color: page.handlesText.length ? theme.fg_dim : theme.fg_faint
                            font.pixelSize: 12
                            elide: Text.ElideRight
                        }

                        // completeness meter
                        RowLayout {
                            Layout.fillWidth: true
                            Layout.topMargin: 6
                            spacing: 10
                            Rectangle {
                                Layout.fillWidth: true
                                Layout.maximumWidth: 320
                                height: 6; radius: 3
                                color: theme.input
                                border.color: theme.border_soft
                                Rectangle {
                                    objectName: "profileCompletionFill"
                                    height: parent.height; radius: 3
                                    width: parent.width * page.completeCount / page.completion.length
                                    color: page.completeCount === page.completion.length ? theme.success : theme.accent
                                    Behavior on width { NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
                                    Behavior on color { ColorAnimation { duration: 220 } }
                                }
                            }
                            Text {
                                objectName: "profileCompletionLabel"
                                text: "Profile " + page.completePercent + "% complete"
                                color: theme.fg_dim
                                font.pixelSize: 11
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            Layout.topMargin: 8
                            spacing: 6
                            FButton { objectName: "uploadPhoto"; text: "Upload\u2026"; compact: true; onClicked: photoPicker.open() }
                            FButton {
                                objectName: "removePhoto"
                                text: "\u2715"
                                compact: true
                                variant: "ghost"
                                enabled: photoF.text.length > 0
                                onClicked: page.clearPhoto()
                            }
                            FField {
                                id: photoF
                                Layout.fillWidth: true
                                placeholderText: "Image path or https:// URL"
                                onEditingFinished: page.refreshPhoto()
                            }
                        }
                        Text {
                            Layout.fillWidth: true
                            visible: text.length > 0
                            text: avatar.status === Image.Error ? "Couldn't load image"
                                : avatar.status === Image.Loading ? "Loading\u2026" : ""
                            color: avatar.status === Image.Error ? theme.danger : theme.fg_faint
                            font.pixelSize: 11
                            wrapMode: Text.WordWrap
                        }
                    }
                }
            }

            // == About you ================================================
            Card {
                objectName: "cardAbout"
                title: "About you"
                uses: "Friday reads this to know who you are and answer your way."
                permission: "profile"

                GridLayout {
                    Layout.fillWidth: true
                    columns: page.wide ? 2 : 1
                    columnSpacing: 12
                    rowSpacing: 2
                    Label2 { text: "Name"; Layout.preferredWidth: 1 }
                    Label2 { text: "Handles"; visible: page.wide; Layout.preferredWidth: 1 }
                    FField { id: nameF; placeholderText: "Ada Lovelace"; Layout.fillWidth: true; Layout.preferredWidth: 1 }
                    Label2 { text: "Handles"; visible: !page.wide; Layout.preferredWidth: 1 }
                    FField { id: devF; placeholderText: "alovelace, ada-dev"; Layout.fillWidth: true; Layout.preferredWidth: 1 }
                }
                Label2 { text: "Bio" }
                TextArea {
                    id: bioF
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.max(96, contentHeight + 22)
                    Behavior on Layout.preferredHeight { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
                    wrapMode: TextEdit.Wrap
                    color: theme.fg
                    font.pixelSize: 12
                    selectByMouse: true
                    selectionColor: theme.hover
                    placeholderText: "Role, stack, working style\u2026"
                    placeholderTextColor: theme.fg_faint
                    padding: 10
                    background: Rectangle {
                        radius: 8; color: theme.input; border.width: 1
                        border.color: bioF.activeFocus ? theme.accent : theme.border
                        Behavior on border.color { ColorAnimation { duration: 160 } }
                    }
                }
                GridLayout {
                    Layout.fillWidth: true
                    columns: page.wide ? 2 : 1
                    columnSpacing: 12
                    rowSpacing: 2
                    Label2 { text: "Interests"; Layout.preferredWidth: 1 }
                    Label2 { text: "Goals"; visible: page.wide; Layout.preferredWidth: 1 }
                    FField { id: interestsF; placeholderText: "AI agents, music, fintech"; Layout.fillWidth: true; Layout.preferredWidth: 1 }
                    Label2 { text: "Goals"; visible: !page.wide; Layout.preferredWidth: 1 }
                    FField { id: goalsF; placeholderText: "Ship a SaaS, learn Rust"; Layout.fillWidth: true; Layout.preferredWidth: 1 }
                }
            }

            // == Links ====================================================
            Card {
                objectName: "cardLinks"
                title: "Links"
                uses: "Friday opens these when you say \u201cmy GitHub\u201d, \u201cmy site\u201d\u2026"
                subtitle: "Where people can find you."
                permission: "profile"

                GridLayout {
                    Layout.fillWidth: true
                    columns: page.wide ? 2 : 1
                    columnSpacing: 12
                    rowSpacing: 6
                    Repeater {
                        id: linkRepeater
                        model: [["website", "Website"], ["portfolio", "Portfolio"], ["github", "GitHub"],
                                ["twitter", "Twitter / X"], ["linkedin", "LinkedIn"], ["telegram", "Telegram"]]
                        delegate: ColumnLayout {
                            required property var modelData
                            readonly property string linkKey: modelData[0]
                            property alias field: linkField
                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            spacing: 2
                            Label2 { text: modelData[1]; Layout.preferredWidth: 1 }
                            FField {
                                id: linkField
                                placeholderText: "https://"
                                Layout.fillWidth: true
                                onTextChanged: page.countLinks()
                            }
                        }
                    }
                }
            }

            // == Emails ===================================================
            Card {
                objectName: "cardEmails"
                title: "Friday's email"
                uses: "Friday's own mailbox, not yours. He signs up to websites with it and reads the verification emails."
                subtitle: "Gmail, Outlook, Yahoo and iCloud need an app password (and IMAP on). Encrypted; the AI never sees it."
                permission: "email_read"

                Empty { visible: emails.count === 0; text: "No email for Friday yet \u2014 add one so he can create accounts." }
                AnimatedList {
                    model: emails
                    delegate: SecretRow {
                        required property int index
                        required property string address
                        required property string password
                        title: address
                        secret: password
                        onRemove: page.confirm.ask("Remove email", "Are you sure you want to remove " + address + "?", () => emails.remove(index))
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    FField { id: newAddr; placeholderText: "Friday's email address"; Layout.fillWidth: true }
                    FField { id: newEpass; placeholderText: "app password"; secret: true; Layout.fillWidth: true }
                    FButton {
                        text: "+ Add email"
                        onClicked: {
                            if (!newAddr.text.trim().length) return
                            emails.append({address: newAddr.text.trim(), password: newEpass.text})
                            newAddr.text = ""; newEpass.text = ""
                        }
                    }
                }
            }

            // == Connect apps =============================================
            Card {
                objectName: "cardApps"
                title: "Apps you use"
                uses: "Context, so Friday knows your toolbox."
                subtitle: "Comma-separated."
                permission: "profile"
                FField { id: appsF; placeholderText: "e.g. VS Code, GitHub, Figma, Slack"; Layout.fillWidth: true }
                Flow {
                    Layout.fillWidth: true
                    spacing: 6
                    visible: appChips.count > 0
                    Repeater {
                        id: appChips
                        model: appsF.text.split(",").map(s => s.trim()).filter(s => s.length)
                        delegate: Rectangle {
                            required property string modelData
                            height: 24; radius: 12
                            width: chipText.implicitWidth + 20
                            color: theme.input
                            border.color: theme.border
                            Text { id: chipText; anchors.centerIn: parent; text: modelData; color: theme.fg_dim; font.pixelSize: 11 }
                        }
                    }
                }
            }

            // == GitHub authors ===========================================
            Card {
                objectName: "cardAuthors"
                title: "GitHub authors"
                uses: "Friday commits and pushes your code as these accounts."
                subtitle: "Username + email per account; the token is its access token (masked, never sent to the AI)."
                permission: "git"

                Empty { visible: authors.count === 0; text: "No GitHub authors yet." }
                AnimatedList {
                    model: authors
                    delegate: Item {
                        id: authorRow
                        required property int index
                        required property string username
                        required property string email
                        required property string token
                        width: ListView.view.width
                        height: 36
                        RowLayout {
                            anchors.fill: parent
                            spacing: 8
                            Text { text: authorRow.username; color: theme.fg; font.pixelSize: 12; font.bold: true }
                            Text { text: authorRow.email; color: theme.fg_dim; font.pixelSize: 11 }
                            FField {
                                id: tokField
                                Layout.fillWidth: true
                                secret: true
                                placeholderText: "token (optional)"
                                text: authorRow.token
                                onTextEdited: authors.setProperty(authorRow.index, "token", text)
                            }
                            FCheck { text: "Show"; checked: tokField.reveal; onToggled: tokField.reveal = checked }
                            FButton {
                                text: "\u2715"; compact: true; variant: "danger"
                                onClicked: page.confirm.ask("Remove GitHub author",
                                    "Are you sure you want to remove the GitHub author " + authorRow.username + "?",
                                    () => authors.remove(authorRow.index))
                            }
                        }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    FField { id: newGhUser; placeholderText: "github username"; Layout.fillWidth: true }
                    FField { id: newGhMail; placeholderText: "author email"; Layout.fillWidth: true }
                    FField { id: newGhTok; placeholderText: "token (optional)"; secret: true; Layout.fillWidth: true }
                    FButton {
                        text: "+ Add author"
                        onClicked: {
                            if (!newGhUser.text.trim().length) return
                            authors.append({username: newGhUser.text.trim(), email: newGhMail.text.trim(), token: newGhTok.text.trim()})
                            newGhUser.text = ""; newGhMail.text = ""; newGhTok.text = ""
                        }
                    }
                }
            }

            // == Web passwords ============================================
            Card {
                objectName: "cardPasswords"
                title: "Web passwords"
                uses: "Friday signs in with these in his Browser. Accounts he creates, and logins you type when he asks, are saved here."
                subtitle: "Encrypted and masked \u2014 passwords go straight into the page; the AI never sees them."
                permission: "web_logins"

                Empty { visible: creds.count === 0; text: "No saved web passwords." }
                AnimatedList {
                    model: creds
                    delegate: SecretRow {
                        required property int index
                        required property string site
                        required property string email
                        required property string username
                        required property string password
                        title: site
                        subtitle: [email, username].filter(s => s.length).join("  \u00b7  ")
                        secret: password
                        onRemove: page.confirm.ask("Remove web password",
                            "Are you sure you want to remove the web password for " + site + "?",
                            () => creds.remove(index))
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    FField { id: newSite; placeholderText: "site url"; Layout.fillWidth: true }
                    FField { id: newMail; placeholderText: "email (optional)"; Layout.fillWidth: true }
                    FField { id: newUser; placeholderText: "username"; Layout.fillWidth: true }
                    FField { id: newPass; placeholderText: "password"; secret: true; Layout.fillWidth: true }
                    FButton {
                        text: "+ Add"
                        onClicked: {
                            if (!newSite.text.trim().length) return
                            creds.append({site: newSite.text.trim(), email: newMail.text, username: newUser.text, password: newPass.text})
                            newSite.text = ""; newMail.text = ""; newUser.text = ""; newPass.text = ""
                        }
                    }
                }
            }
        }
    }

    JumpPills {
        anchors { right: parent.right; bottom: saveBar.top; margins: 14 }
        flick: flick
        wheel: wheel
    }

    // == Save bar: pinned, always visible ====================================
    Rectangle {
        id: saveBar
        objectName: "profileSaveBar"
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 58
        color: theme.panel
        Rectangle { anchors { left: parent.left; right: parent.right; top: parent.top } height: 1; color: theme.border_soft }

        RowLayout {
            anchors { verticalCenter: parent.verticalCenter; horizontalCenter: parent.horizontalCenter }
            width: page.contentWidth
            spacing: 10
            Text {
                id: saveStatus
                objectName: "profileSaveStatus"
                color: text.indexOf("FAILED") >= 0 ? theme.danger : theme.success
                font.pixelSize: 12
                opacity: 0
                Layout.fillWidth: true
                elide: Text.ElideRight
            }
            Text {
                text: "Ctrl+S"
                color: theme.fg_faint
                font.pixelSize: 11
                visible: saveStatus.opacity < 0.05
            }
            FButton {
                objectName: "saveProfile"
                text: "Save profile"
                variant: "primary"
                onClicked: page.save()
            }
        }
    }

    SequentialAnimation {
        id: statusFade
        OpacityAnimator { target: saveStatus; from: 0; to: 1; duration: 200 }
        PauseAnimation { duration: 3200 }
        OpacityAnimator { target: saveStatus; to: 0; duration: 600 }
    }

    // -- small local components -------------------------------------------
    // A titled section card; children stack in a column inside it.
    component Card: Rectangle {
        id: card
        default property alias content: cardBody.data
        property string title
        property string subtitle
        property string uses             // hover hint on the permission badge
        property string permission       // the Permissions switch that governs it
        readonly property var permState: permission ? backend.permissionStates[permission] : null
        readonly property bool allowed: !permState || (permState.on && !permState.blocked)
        property int padding: 18
        Layout.fillWidth: true
        implicitHeight: cardCol.implicitHeight + 2 * padding
        radius: 12
        color: theme.panel
        border.color: theme.border_soft
        ColumnLayout {
            id: cardCol
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: card.padding }
            spacing: 8
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                visible: card.title.length > 0
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Text { text: card.title; color: theme.fg_bright; font.pixelSize: 15; font.bold: true; Layout.fillWidth: true }
                    Rectangle {
                        objectName: card.objectName + "_perm"
                        visible: card.permission.length > 0
                        implicitWidth: permBadgeRow.implicitWidth + 14
                        implicitHeight: 20
                        radius: 10
                        readonly property color tint: card.allowed ? theme.success : theme.warn
                        color: Qt.rgba(tint.r, tint.g, tint.b, 0.12)
                        border.color: Qt.rgba(tint.r, tint.g, tint.b, 0.36)
                        Row {
                            id: permBadgeRow
                            anchors.centerIn: parent
                            spacing: 5
                            Rectangle {
                                width: 6; height: 6; radius: 3
                                anchors.verticalCenter: parent.verticalCenter
                                color: parent.parent.tint
                            }
                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                text: card.allowed ? "Active" : "Locked"
                                color: parent.parent.tint
                                font.pixelSize: 10
                                font.bold: true
                            }
                        }
                        HoverHandler { id: permHover }
                        ToolTip.visible: permHover.hovered && (card.uses.length > 0 || card.subtitle.length > 0)
                        ToolTip.delay: 300
                        ToolTip.text: card.uses.length > 0 ? card.uses : card.subtitle
                    }
                }
                Rectangle { Layout.fillWidth: true; Layout.topMargin: 2; height: 1; color: theme.border_soft }
            }
            ColumnLayout {
                id: cardBody
                Layout.fillWidth: true
                spacing: 4
            }
        }
    }
    component Label2: Text {
        color: theme.fg_dim
        font.pixelSize: 11
        Layout.topMargin: 6
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
    }
    component Empty: Text {
        color: theme.fg_faint
        font.pixelSize: 11
        font.italic: true
        Layout.fillWidth: true
        Layout.bottomMargin: 4
    }
    // A non-scrolling list whose rows animate in and out.
    component AnimatedList: ListView {
        Layout.fillWidth: true
        Layout.preferredHeight: contentHeight
        Behavior on Layout.preferredHeight { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } }
        interactive: false
        spacing: 2
        add: Transition {
            ParallelAnimation {
                NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 240 }
                NumberAnimation { property: "x"; from: -16; to: 0; duration: 280; easing.type: Easing.OutCubic }
            }
        }
        remove: Transition {
            ParallelAnimation {
                NumberAnimation { property: "opacity"; to: 0; duration: 180 }
                NumberAnimation { property: "x"; to: 24; duration: 200; easing.type: Easing.InCubic }
            }
        }
        displaced: Transition { NumberAnimation { properties: "y"; duration: 240; easing.type: Easing.OutCubic } }
    }
    component SecretRow: Item {
        id: secretRow
        property string title
        property string subtitle
        property string secret
        property bool shown: false
        signal remove()
        width: ListView.view ? ListView.view.width : 300
        height: 32
        RowLayout {
            anchors.fill: parent
            spacing: 8
            Text { text: secretRow.title; color: theme.fg; font.pixelSize: 12; font.bold: true }
            Text { text: secretRow.subtitle; color: theme.fg_dim; font.pixelSize: 11; visible: text.length > 0 }
            Text {
                text: secretRow.shown ? secretRow.secret : backend.maskSecret(secretRow.secret)
                color: theme.fg_dim
                font.pixelSize: secretRow.shown ? 11 : 12
                font.family: secretRow.shown ? "Consolas" : Qt.application.font.family
                Layout.fillWidth: true
                elide: Text.ElideRight
            }
            FButton { text: secretRow.shown ? "Hide" : "Show"; compact: true; variant: "ghost"; onClicked: secretRow.shown = !secretRow.shown }
            FButton { text: "\u2715"; compact: true; variant: "danger"; onClicked: secretRow.remove() }
        }
    }
}
