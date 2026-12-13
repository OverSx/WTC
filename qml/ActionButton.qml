import QtQuick
import QtQuick.Controls

Button {
    id: control
    property bool primary: false
    property bool quiet: false
    property color disabledTextColor: "#9ca7a3"
    implicitHeight: 42
    leftPadding: 17
    rightPadding: 17
    font.pixelSize: 13
    font.weight: Font.DemiBold
    hoverEnabled: true
    contentItem: Text {
        text: control.text
        font: control.font
        color: !control.enabled ? control.disabledTextColor : (control.primary ? "white" : "#255a49")
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
    }
    background: Rectangle {
        radius: 9
        color: !control.enabled ? "#d8e1dc" : control.primary ? (control.down ? "#174c3b" : control.hovered ? "#246b52" : "#2c7a5e")
                               : control.hovered ? "#e8efea" : control.quiet ? "transparent" : "white"
        border.color: control.primary || control.quiet ? "transparent" : "#dce5de"
        border.width: control.activeFocus ? 2 : 1
    }
}
