import QtQuick

Canvas {
    id: iconCanvas

    property string name: "wallpaper"
    property color color: "#B4B4BC"
    property real strokeWidth: 1.4

    implicitWidth: 16
    implicitHeight: 16

    onColorChanged: requestPaint()
    onNameChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()

    onPaint: {
        if (width <= 0 || height <= 0)
            return
        var ctx = getContext("2d")
        ctx.reset()
        var s = Math.min(width, height) / 16.0
        ctx.scale(s, s)
        ctx.strokeStyle = color.toString()
        ctx.fillStyle = color.toString()
        ctx.lineWidth = strokeWidth
        ctx.lineCap = "round"
        ctx.lineJoin = "round"

        if (name === "wallpaper") {
            ctx.beginPath()
            ctx.roundedRect(2, 2.5, 12, 11, 2, 2)
            ctx.stroke()
            ctx.beginPath()
            ctx.arc(5.5, 6, 1.1, 0, Math.PI * 2)
            ctx.fill()
            ctx.beginPath()
            ctx.moveTo(3.2, 11.5)
            ctx.lineTo(6.8, 8.2)
            ctx.lineTo(9.4, 10.6)
            ctx.lineTo(11.2, 8.9)
            ctx.lineTo(13.2, 11.5)
            ctx.stroke()
        } else if (name === "clock") {
            ctx.beginPath()
            ctx.arc(8, 8, 5.6, 0, Math.PI * 2)
            ctx.stroke()
            ctx.beginPath()
            ctx.moveTo(8, 4.8)
            ctx.lineTo(8, 8.2)
            ctx.lineTo(10.5, 9.7)
            ctx.stroke()
        } else if (name === "login") {
            ctx.beginPath()
            ctx.roundedRect(2.2, 4.2, 11.6, 7.6, 2, 2)
            ctx.stroke()
            ctx.beginPath()
            ctx.arc(5.4, 8, 1.0, 0, Math.PI * 2)
            ctx.arc(8.2, 8, 1.0, 0, Math.PI * 2)
            ctx.arc(11.0, 8, 1.0, 0, Math.PI * 2)
            ctx.fill()
        } else if (name === "appearance") {
            ctx.beginPath()
            ctx.moveTo(2.5, 4.5)
            ctx.lineTo(13.5, 4.5)
            ctx.moveTo(2.5, 8)
            ctx.lineTo(13.5, 8)
            ctx.moveTo(2.5, 11.5)
            ctx.lineTo(13.5, 11.5)
            ctx.stroke()
            ctx.beginPath()
            ctx.arc(6, 4.5, 1.5, 0, Math.PI * 2)
            ctx.fill()
            ctx.beginPath()
            ctx.arc(10.5, 8, 1.5, 0, Math.PI * 2)
            ctx.fill()
            ctx.beginPath()
            ctx.arc(5.5, 11.5, 1.5, 0, Math.PI * 2)
            ctx.fill()
        } else if (name === "depth") {
            ctx.beginPath()
            ctx.moveTo(8, 2.2)
            ctx.lineTo(13.8, 5.2)
            ctx.lineTo(8, 8.2)
            ctx.lineTo(2.2, 5.2)
            ctx.closePath()
            ctx.stroke()
            ctx.beginPath()
            ctx.moveTo(2.6, 8.3)
            ctx.lineTo(8, 11.1)
            ctx.lineTo(13.4, 8.3)
            ctx.stroke()
            ctx.beginPath()
            ctx.moveTo(2.6, 11.2)
            ctx.lineTo(8, 14.0)
            ctx.lineTo(13.4, 11.2)
            ctx.stroke()
        } else if (name === "lockscreen") {
            ctx.beginPath()
            ctx.roundedRect(3.2, 7.2, 9.6, 6.4, 1.6, 1.6)
            ctx.stroke()
            ctx.beginPath()
            ctx.arc(8, 6.6, 2.6, Math.PI, 0)
            ctx.stroke()
        } else if (name === "preview") {
            ctx.beginPath()
            ctx.roundedRect(2, 2.5, 12, 9, 1.8, 1.8)
            ctx.stroke()
            ctx.beginPath()
            ctx.moveTo(5.5, 13.5)
            ctx.lineTo(10.5, 13.5)
            ctx.moveTo(8, 11.5)
            ctx.lineTo(8, 13.5)
            ctx.stroke()
        } else if (name === "setup") {
            ctx.beginPath()
            ctx.arc(8, 8, 5.5, 0, Math.PI * 2)
            ctx.stroke()
            ctx.beginPath()
            ctx.moveTo(5.4, 8.2)
            ctx.lineTo(7.3, 10.1)
            ctx.lineTo(10.9, 6.2)
            ctx.stroke()
        } else if (name === "settings") {
            ctx.beginPath()
            ctx.arc(8, 8, 2.2, 0, Math.PI * 2)
            ctx.stroke()
            ctx.beginPath()
            ctx.arc(8, 8, 5.0, 0, Math.PI * 2)
            ctx.stroke()
        } else if (name === "folder") {
            ctx.beginPath()
            ctx.moveTo(2, 4.2)
            ctx.lineTo(2, 12.2)
            ctx.quadraticCurveTo(2, 13, 2.8, 13)
            ctx.lineTo(13.2, 13)
            ctx.quadraticCurveTo(14, 13, 14, 12.2)
            ctx.lineTo(14, 5.8)
            ctx.quadraticCurveTo(14, 5, 13.2, 5)
            ctx.lineTo(8.2, 5)
            ctx.lineTo(6.8, 3.4)
            ctx.lineTo(2.8, 3.4)
            ctx.quadraticCurveTo(2, 3.4, 2, 4.2)
            ctx.stroke()
        } else if (name === "refresh") {
            ctx.beginPath()
            ctx.arc(8, 8, 4.8, 0.4, Math.PI * 1.75)
            ctx.stroke()
            ctx.beginPath()
            ctx.moveTo(11.3, 3.4)
            ctx.lineTo(12.4, 5.7)
            ctx.lineTo(9.9, 5.9)
            ctx.stroke()
        } else if (name === "undo") {
            ctx.beginPath()
            ctx.moveTo(5.2, 4.2)
            ctx.lineTo(2.8, 6.6)
            ctx.lineTo(5.2, 9.0)
            ctx.stroke()
            ctx.beginPath()
            ctx.moveTo(3.2, 6.6)
            ctx.lineTo(9.6, 6.6)
            ctx.arc(9.6, 9.4, 2.8, -Math.PI / 2, Math.PI / 2)
            ctx.lineTo(6.0, 12.2)
            ctx.stroke()
        } else if (name === "check") {
            ctx.beginPath()
            ctx.moveTo(3.5, 8.3)
            ctx.lineTo(6.5, 11.3)
            ctx.lineTo(12.5, 4.8)
            ctx.stroke()
        } else if (name === "close") {
            ctx.beginPath()
            ctx.moveTo(4.2, 4.2)
            ctx.lineTo(11.8, 11.8)
            ctx.moveTo(11.8, 4.2)
            ctx.lineTo(4.2, 11.8)
            ctx.stroke()
        } else if (name === "chevron") {
            ctx.beginPath()
            ctx.moveTo(4.5, 6.3)
            ctx.lineTo(8, 9.8)
            ctx.lineTo(11.5, 6.3)
            ctx.stroke()
        } else if (name === "panel") {
            ctx.beginPath()
            ctx.roundedRect(2, 2.8, 12, 10.4, 1.8, 1.8)
            ctx.stroke()
            ctx.beginPath()
            ctx.moveTo(10, 2.8)
            ctx.lineTo(10, 13.2)
            ctx.stroke()
        } else if (name === "brand") {
            ctx.beginPath()
            ctx.roundedRect(2.2, 3.8, 8.5, 8.5, 2, 2)
            ctx.stroke()
            ctx.beginPath()
            ctx.roundedRect(5.3, 2.2, 8.5, 8.5, 2, 2)
            ctx.stroke()
        }
    }
}
