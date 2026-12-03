import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtQuick.Pdf

// PDF pages (Qt PDF): scroll, page jump, zoom.
Item {
    id: pane
    PdfDocument {
        id: doc
        source: ide.state.mediaUrl
        onStatusChanged: function() {
            if (doc.status === PdfDocument.Ready)
                ide.call("set_media_info", ["PDF · " + doc.pageCount + (doc.pageCount === 1 ? " page" : " pages")])
        }
    }
    PdfMultiPageView {
        id: view
        objectName: "pdfView"
        anchors.fill: parent
        anchors.bottomMargin: 36
        document: doc
    }
    Rectangle {
        anchors.bottom: parent.bottom
        width: parent.width
        height: 36
        color: ide.colors.panel
        RowLayout {
            anchors.centerIn: parent
            spacing: 6
            IconButton { icon: "chevron-up"; tip: "Previous page"; onClicked: view.goToPage(Math.max(0, view.currentPage - 1)) }
            Text {
                text: (view.currentPage + 1) + " / " + doc.pageCount
                color: ide.colors.fg_dim; font.pixelSize: 12
                Layout.preferredWidth: 64; horizontalAlignment: Text.AlignHCenter
            }
            IconButton { icon: "chevron-down"; tip: "Next page"; onClicked: view.goToPage(Math.min(doc.pageCount - 1, view.currentPage + 1)) }
            Item { Layout.preferredWidth: 12 }
            IconButton { icon: "zoom-out"; tip: "Zoom out"; onClicked: view.renderScale = Math.max(0.25, view.renderScale / 1.2) }
            Text { text: Math.round(view.renderScale * 100) + "%"; color: ide.colors.fg_dim; font.pixelSize: 12; Layout.preferredWidth: 46; horizontalAlignment: Text.AlignHCenter }
            IconButton { icon: "zoom-in"; tip: "Zoom in"; onClicked: view.renderScale = Math.min(6, view.renderScale * 1.2) }
            IconButton { icon: "fit"; tip: "Fit width"; onClicked: view.scaleToWidth(view.width, view.height) }
            FlatButton { text: "Text"; onClicked: ide.call("pdf_show_text", []) }
            IconButton { icon: "external"; tip: "Open with the system viewer"; onClicked: ide.call("open_externally", []) }
        }
    }
}
