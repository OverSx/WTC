import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: number
    property int value: 30
    property int minimum: 1
    property int maximum: 1440
    property int stepSize: 1
    implicitWidth: 138
    implicitHeight: 42
    radius: 9
    color: "white"
    border.color: numericText.activeFocus ? "#8fb07e" : "#dce5d6"
    function setValue(next) {
        value = Math.max(minimum, Math.min(maximum, next))
        numericText.text = String(value)
    }
    function commit() {
        var parsed = Number(numericText.text)
        setValue(numericText.text.trim() && isFinite(parsed) ? Math.round(parsed) : value)
    }
    function adjust(direction) { commit(); setValue(value + direction * stepSize) }
    RowLayout {
        anchors.fill: parent
        anchors.margins: 3
        spacing: 0
        Button {
            id: minus
            Layout.preferredWidth: 30
            Layout.fillHeight: true
            onClicked: number.adjust(-1)
            Accessible.name: "Уменьшить на " + number.stepSize
            contentItem: Text { text: "−"; color: "#4d7257"; font.pixelSize: 20; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
            background: Rectangle { radius: 6; color: minus.hovered ? "#edf2e7" : "transparent" }
        }
        TextField {
            id: numericText
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            padding: 0
            text: String(number.value)
            color: "#294332"
            font.pixelSize: 14
            horizontalAlignment: Text.AlignHCenter
            selectByMouse: true
            selectionColor: "#dfead6"
            selectedTextColor: "#294332"
            background: null
            validator: IntValidator { bottom: number.minimum; top: number.maximum }
            onEditingFinished: number.commit()
            Keys.onUpPressed: number.adjust(1)
            Keys.onDownPressed: number.adjust(-1)
        }
        Button {
            id: plus
            Layout.preferredWidth: 30
            Layout.fillHeight: true
            onClicked: number.adjust(1)
            Accessible.name: "Увеличить на " + number.stepSize
            contentItem: Text { text: "+"; color: "#4d7257"; font.pixelSize: 20; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
            background: Rectangle { radius: 6; color: plus.hovered ? "#edf2e7" : "transparent" }
        }
    }
}
