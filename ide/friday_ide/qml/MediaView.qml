import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

// Image viewer (zoom / fit / pan), PDF viewer (PdfPane.qml) and an
// "open externally" card for audio/video.
Rectangle {
    id: mv
    color: ide.colors.editor
    readonly property string kind: ide.state.mediaKind

    // ---- image ------------------------------------------------------------
    Item {
        anchors.fill: parent
        visible: mv.kind === "image"
        property real zoom: 1
        property bool fit: true
        id: imgPane

        Flickable {
            id: imgFlick
            anchors.fill: parent
            anchors.bottomMargin: 36
            clip: true
            contentWidth: Math.max(width, img.width)
            contentHeight: Math.max(height, img.height)
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { }
            ScrollBar.horizontal: ScrollBar { }
            Image {
                id: img
                objectName: "mediaImage"
                readonly property int loadStatus: status     // plain int for tests/tools
                property string fallback: ""          // pure-Python decode, when Qt can't
                property string triedFor: ""
                source: mv.kind !== "image" ? "" : (fallback !== "" && triedFor === ide.state.mediaUrl
                                                    ? fallback : ide.state.mediaUrl)
                onStatusChanged: function() {
                    if (img.status === Image.Ready)
                        ide.call("set_media_info", [img.sourceSize.width + " x " + img.sourceSize.height + " px"])
                    else if (img.status === Image.Error && img.triedFor !== ide.state.mediaUrl) {
                        img.triedFor = ide.state.mediaUrl
                        img.fallback = ide.call("media_fallback_url", [])
                    }
                }
                asynchronous: true
                cache: false
                smooth: true
                mipmap: true
                fillMode: Image.PreserveAspectFit
                readonly property real fitScale: sourceSize.width > 0
                    ? Math.min(1, (imgFlick.width - 40) / sourceSize.width, (imgFlick.height - 40) / sourceSize.height) : 1
                readonly property real scale_: imgPane.fit ? fitScale : imgPane.zoom
                width: sourceSize.width * scale_
                height: sourceSize.height * scale_
                x: Math.max(0, (imgFlick.width - width) / 2)
                y: Math.max(0, (imgFlick.height - height) / 2)
            }
            WheelHandler {
                acceptedModifiers: Qt.ControlModifier
                onWheel: (e) => { imgPane.zoom = Math.max(0.05, Math.min(16, img.scale_ * (e.angleDelta.y > 0 ? 1.15 : 1 / 1.15))); imgPane.fit = false }
            }
        }
        Text {
            anchors.centerIn: parent
            visible: img.status === Image.Error
            text: "This image can't be displayed."
            color: ide.colors.fg_dim
        }
        Rectangle {
            anchors.bottom: parent.bottom
            width: parent.width
            height: 36
            color: ide.colors.panel
            RowLayout {
                anchors.centerIn: parent
                spacing: 6
                IconButton { icon: "zoom-out"; tip: "Zoom out"; onClicked: { imgPane.zoom = Math.max(0.05, img.scale_ / 1.25); imgPane.fit = false } }
                Text { text: Math.round(img.scale_ * 100) + "%"; color: ide.colors.fg_dim; font.pixelSize: 12; Layout.preferredWidth: 46; horizontalAlignment: Text.AlignHCenter }
                IconButton { icon: "zoom-in"; tip: "Zoom in"; onClicked: { imgPane.zoom = Math.min(16, img.scale_ * 1.25); imgPane.fit = false } }
                IconButton { icon: "fit"; tip: "Fit"; active: imgPane.fit; onClicked: imgPane.fit = true }
                FlatButton { text: "100%"; onClicked: { imgPane.zoom = 1; imgPane.fit = false } }
                IconButton { icon: "external"; tip: "Open with the system viewer"; onClicked: ide.call("open_externally", []) }
            }
        }
    }

    // ---- pdf ----------------------------------------------------------------
    Loader {
        id: pdfLoader
        anchors.fill: parent
        active: mv.kind === "pdf"
        visible: active
        source: "PdfPane.qml"
    }
    ColumnLayout {
        anchors.centerIn: parent
        visible: mv.kind === "pdf" && pdfLoader.status === Loader.Error
        spacing: 12
        Text { text: "Qt's PDF viewer isn't installed (PySide6-Addons)."; color: ide.colors.fg_dim; Layout.alignment: Qt.AlignHCenter }
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: 8
            FlatButton { text: "Show the text"; primary: true; onClicked: ide.call("pdf_show_text", []) }
            FlatButton { text: "Open with the system viewer"; onClicked: ide.call("open_externally", []) }
        }
    }

    // ---- audio / video --------------------------------------------------------
    ColumnLayout {
        anchors.centerIn: parent
        visible: mv.kind === "av"
        spacing: 14
        Icon { Layout.alignment: Qt.AlignHCenter; width: 48; height: 48; name: "run"; color: ide.colors.fg_faint }
        Text {
            Layout.alignment: Qt.AlignHCenter
            text: ide.state.mediaPath.split(/[\\/]/).pop()
            color: ide.colors.fg
            font.pixelSize: 14
        }
        Text {
            Layout.alignment: Qt.AlignHCenter
            text: "Audio and video play in your system's media player."
            color: ide.colors.fg_dim
            font.pixelSize: 12
        }
        FlatButton { Layout.alignment: Qt.AlignHCenter; text: "Play externally"; primary: true; onClicked: ide.call("open_externally", []) }
    }
}
