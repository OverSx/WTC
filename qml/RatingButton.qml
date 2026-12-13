import QtQuick
import QtQuick.Controls

Button {
    id: feedback
    property bool selected: false
    property bool negative: false
    readonly property color iconColor: selected ? (negative ? "#c64c43" : "#2c7a5e") : "#89968e"
    implicitWidth: 26
    implicitHeight: 28
    padding: 3
    contentItem: Image {
        sourceSize.width: 22
        sourceSize.height: 22
        fillMode: Image.PreserveAspectFit
        rotation: feedback.negative ? 180 : 0
        source: "data:image/svg+xml;utf8," + encodeURIComponent(
            "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='" + (feedback.selected ? feedback.iconColor : "none")
            + "' stroke='" + feedback.iconColor + "' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round'>"
            + "<path d='M7 10v12M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H3a1 1 0 0 1-1-1V11a1 1 0 0 1 1-1h2.76a2 2 0 0 0 1.79-1.11L11 2a3.13 3.13 0 0 1 4 3.88Z'/></svg>")
    }
    background: Rectangle {
        color: "transparent"
    }
}
