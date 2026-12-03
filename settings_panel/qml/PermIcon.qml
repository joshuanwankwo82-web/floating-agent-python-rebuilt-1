import QtQuick

// Line icons for the Permissions page, drawn on a canvas so they look the
// same on every system (no icon font needed). 20x20 design grid.
Canvas {
    id: icon
    property string name
    property color color: theme.fg
    property real lineWidth: 1.6
    implicitWidth: 20
    implicitHeight: 20
    onNameChanged: requestPaint()
    onColorChanged: requestPaint()
    onWidthChanged: requestPaint()

    onPaint: {
        const ctx = getContext("2d")
        ctx.reset()
        const k = Math.min(width, height) / 20
        ctx.scale(k, k)
        ctx.strokeStyle = icon.color
        ctx.fillStyle = icon.color
        ctx.lineWidth = icon.lineWidth
        ctx.lineCap = "round"
        ctx.lineJoin = "round"
        const P = Math.PI
        function rr(x, y, w, h, r) {
            ctx.beginPath()
            ctx.moveTo(x + r, y); ctx.lineTo(x + w - r, y); ctx.arcTo(x + w, y, x + w, y + r, r)
            ctx.lineTo(x + w, y + h - r); ctx.arcTo(x + w, y + h, x + w - r, y + h, r)
            ctx.lineTo(x + r, y + h); ctx.arcTo(x, y + h, x, y + h - r, r)
            ctx.lineTo(x, y + r); ctx.arcTo(x, y, x + r, y, r)
            ctx.closePath()
        }
        function line(pts) {
            ctx.beginPath(); ctx.moveTo(pts[0], pts[1])
            for (let i = 2; i < pts.length; i += 2) ctx.lineTo(pts[i], pts[i + 1])
            ctx.stroke()
        }
        function dot(x, y, r) { ctx.beginPath(); ctx.arc(x, y, r, 0, 2 * P); ctx.fill() }

        switch (icon.name) {
        case "mic":
            rr(7, 2.5, 6, 10, 3); ctx.stroke()
            ctx.beginPath(); ctx.arc(10, 9.5, 5.5, 0.15 * P, 0.85 * P); ctx.stroke()
            line([10, 15, 10, 17.5]); line([7, 17.5, 13, 17.5]); break
        case "speaker":
            ctx.beginPath(); ctx.moveTo(3, 7.5); ctx.lineTo(6, 7.5); ctx.lineTo(10, 4)
            ctx.lineTo(10, 16); ctx.lineTo(6, 12.5); ctx.lineTo(3, 12.5); ctx.closePath(); ctx.stroke()
            ctx.beginPath(); ctx.arc(10.5, 10, 3.5, -0.3 * P, 0.3 * P); ctx.stroke()
            ctx.beginPath(); ctx.arc(10.5, 10, 6.5, -0.3 * P, 0.3 * P); ctx.stroke(); break
        case "bell":
            ctx.beginPath(); ctx.moveTo(4.5, 14); ctx.lineTo(15.5, 14)
            ctx.quadraticCurveTo(14, 12.5, 14, 9.5); ctx.arc(10, 8.5, 4, 0, P, true)
            ctx.quadraticCurveTo(6, 12.5, 4.5, 14); ctx.closePath(); ctx.stroke()
            ctx.beginPath(); ctx.arc(10, 15.5, 1.8, 0, P); ctx.stroke(); break
        case "search":
            ctx.beginPath(); ctx.arc(8.5, 8.5, 5, 0, 2 * P); ctx.stroke(); line([12.3, 12.3, 16.5, 16.5]); break
        case "globe":
            ctx.beginPath(); ctx.arc(10, 10, 7, 0, 2 * P); ctx.stroke()
            ctx.beginPath(); ctx.ellipse(7, 3, 6, 14); ctx.stroke()
            line([3, 10, 17, 10]); line([4.2, 6.5, 15.8, 6.5]); line([4.2, 13.5, 15.8, 13.5]); break
        case "document":
            ctx.beginPath(); ctx.moveTo(5, 2.5); ctx.lineTo(11.5, 2.5); ctx.lineTo(15, 6); ctx.lineTo(15, 17.5)
            ctx.lineTo(5, 17.5); ctx.closePath(); ctx.stroke()
            line([11.5, 2.5, 11.5, 6, 15, 6]); line([7.5, 10, 12.5, 10]); line([7.5, 13, 12.5, 13]); break
        case "edit":
            ctx.beginPath(); ctx.moveTo(4, 16); ctx.lineTo(4.5, 12.5); ctx.lineTo(13, 4); ctx.lineTo(16, 7)
            ctx.lineTo(7.5, 15.5); ctx.closePath(); ctx.stroke(); line([11, 6, 14, 9]); line([10, 17, 16.5, 17]); break
        case "apps":
            rr(3, 3, 6, 6, 1.5); ctx.stroke(); rr(11, 3, 6, 6, 1.5); ctx.stroke()
            rr(3, 11, 6, 6, 1.5); ctx.stroke(); rr(11, 11, 6, 6, 1.5); ctx.stroke(); break
        case "keyboard":
            rr(2, 5, 16, 10, 2); ctx.stroke()
            for (let i = 0; i < 5; ++i) { dot(5 + i * 2.5, 8.2, 0.75) }
            for (let j = 0; j < 4; ++j) { dot(6.2 + j * 2.5, 10.6, 0.75) }
            line([7, 12.8, 13, 12.8]); break
        case "code":
            line([7, 5.5, 2.8, 10, 7, 14.5]); line([13, 5.5, 17.2, 10, 13, 14.5]); line([11.2, 4, 8.8, 16]); break
        case "terminal":
            rr(2.5, 3.5, 15, 13, 2); ctx.stroke(); line([5.5, 8, 8, 10, 5.5, 12]); line([9.5, 13, 14, 13]); break
        case "trash":
            line([3.5, 5.5, 16.5, 5.5]); line([8, 5.5, 8, 3.5, 12, 3.5, 12, 5.5])
            ctx.beginPath(); ctx.moveTo(5, 5.5); ctx.lineTo(6, 17); ctx.lineTo(14, 17); ctx.lineTo(15, 5.5); ctx.stroke()
            line([8.5, 8.5, 8.7, 14]); line([11.5, 8.5, 11.3, 14]); break
        case "branch":
            ctx.beginPath(); ctx.arc(6, 4.5, 2, 0, 2 * P); ctx.stroke()
            ctx.beginPath(); ctx.arc(6, 15.5, 2, 0, 2 * P); ctx.stroke()
            ctx.beginPath(); ctx.arc(14, 6.5, 2, 0, 2 * P); ctx.stroke()
            line([6, 6.5, 6, 13.5])
            ctx.beginPath(); ctx.moveTo(14, 8.5); ctx.bezierCurveTo(14, 12, 6, 10.5, 6, 13.5); ctx.stroke(); break
        case "memory":
            ctx.beginPath(); ctx.moveTo(10, 4)
            ctx.bezierCurveTo(6, 2, 2.5, 5.5, 4.5, 9); ctx.bezierCurveTo(2, 12, 5, 16.5, 8.5, 15.5)
            ctx.lineTo(10, 17); ctx.lineTo(11.5, 15.5)
            ctx.bezierCurveTo(15, 16.5, 18, 12, 15.5, 9); ctx.bezierCurveTo(17.5, 5.5, 14, 2, 10, 4)
            ctx.stroke(); line([10, 4, 10, 15]); break
        case "calendar":
            rr(3, 4, 14, 13, 2); ctx.stroke(); line([3, 8, 17, 8]); line([7, 2.5, 7, 5.5]); line([13, 2.5, 13, 5.5])
            dot(7, 11.5, 0.9); dot(10, 11.5, 0.9); dot(13, 11.5, 0.9); dot(7, 14.3, 0.9); dot(10, 14.3, 0.9); break
        case "check":
            rr(3, 3, 14, 14, 3); ctx.stroke(); line([6.5, 10.2, 9, 12.7, 13.8, 7.5]); break
        case "shield":
            ctx.beginPath(); ctx.moveTo(10, 2.5); ctx.lineTo(16, 5); ctx.lineTo(16, 9.5)
            ctx.bezierCurveTo(16, 13.5, 13.5, 16, 10, 17.5); ctx.bezierCurveTo(6.5, 16, 4, 13.5, 4, 9.5)
            ctx.lineTo(4, 5); ctx.closePath(); ctx.stroke(); line([7.3, 10, 9.3, 12, 12.9, 8.2]); break
        case "lock":
            rr(4.5, 9, 11, 8.5, 2); ctx.stroke()
            ctx.beginPath(); ctx.arc(10, 8, 3.2, P, 0); ctx.stroke(); line([6.8, 8, 6.8, 9]); line([13.2, 8, 13.2, 9])
            dot(10, 13, 1); break
        case "user":
            ctx.beginPath(); ctx.arc(10, 7, 3.2, 0, 2 * P); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(4, 17); ctx.bezierCurveTo(4, 12.5, 16, 12.5, 16, 17); ctx.stroke(); break
        case "userplus":
            ctx.beginPath(); ctx.arc(8.5, 7, 3, 0, 2 * P); ctx.stroke()
            ctx.beginPath(); ctx.moveTo(3, 17); ctx.bezierCurveTo(3, 12.6, 14, 12.6, 14, 17); ctx.stroke()
            line([15.5, 5, 15.5, 10]); line([13, 7.5, 18, 7.5]); break
        case "mail":
            rr(3, 5, 14, 10.5, 2); ctx.stroke(); line([3.6, 6, 10, 11, 16.4, 6]); break
        case "send":
            ctx.beginPath(); ctx.moveTo(3, 9.5); ctx.lineTo(17, 3.5); ctx.lineTo(12, 17); ctx.lineTo(9.5, 11); ctx.closePath(); ctx.stroke()
            line([9.5, 11, 17, 3.5]); break
        case "image":
            rr(3, 4, 14, 12, 2); ctx.stroke(); dot(7.3, 8, 1.3)
            line([3.5, 14.5, 8, 10.5, 11, 13, 13.5, 11, 16.5, 14]); break
        case "palette":
            ctx.beginPath(); ctx.moveTo(10, 3); ctx.bezierCurveTo(4, 3, 2.5, 9, 4, 12.5)
            ctx.bezierCurveTo(5.5, 16, 9, 17.5, 10.5, 17); ctx.bezierCurveTo(12, 16.5, 10.5, 14.5, 11.5, 13.5)
            ctx.bezierCurveTo(12.5, 12.5, 17, 14, 17, 10); ctx.bezierCurveTo(17, 6, 14, 3, 10, 3); ctx.stroke()
            dot(7, 8, 1); dot(10.5, 6.5, 1); dot(13.8, 8.7, 1); dot(6.5, 11.8, 1); break
        case "key":
            ctx.beginPath(); ctx.arc(7, 13, 3.4, 0, 2 * P); ctx.stroke()
            line([9.4, 10.6, 16.5, 3.5]); line([13.5, 6.5, 15.5, 8.5]); line([15, 5, 17, 7]); break
        default:
            ctx.beginPath(); ctx.arc(10, 10, 6, 0, 2 * P); ctx.stroke()
        }
    }
}
