import QtQuick
import QtQuick.Controls

ComboBox {
    id: control
    implicitHeight: 42
    leftPadding: 12
    rightPadding: 32
    contentItem: Text {
        text: control.displayText
        color: "#294332"
        font.pixelSize: 14
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    indicator: Image {
        width: 16; height: 16
        x: control.width - width - 12
        y: (control.height - height) / 2
        sourceSize.width: 16; sourceSize.height: 16
        source: "data:image/svg+xml;utf8," + encodeURIComponent("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16' fill='none'><path d='M4 6L8 10L12 6' stroke='#6e8965' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round'/></svg>")
    }
    background: Rectangle { radius: 9; color: "white"; border.color: control.activeFocus ? "#8fb07e" : "#dce5d6" }
    delegate: ItemDelegate {
        id: option
        required property int index
        required property string modelData
        width: control.width - 12
        implicitHeight: 38
        highlighted: control.highlightedIndex === index
        contentItem: Text { text: option.modelData; color: "#294332"; font.pixelSize: 14; verticalAlignment: Text.AlignVCenter }
        background: Rectangle { radius: 7; color: option.highlighted || option.hovered ? "#eaf1e2" : "white" }
        onClicked: { control.currentIndex = index; control.activated(index); control.popup.close() }
    }
    popup: Popup {
        y: control.height + 5
        width: control.width
        padding: 6
        implicitHeight: Math.min(260, contentItem.implicitHeight + 12)
        background: Rectangle { color: "white"; radius: 10; border.color: "#dce5d6" }
        contentItem: ListView {
            clip: true
            implicitHeight: contentHeight
            model: control.popup.visible ? control.delegateModel : null
            currentIndex: control.highlightedIndex
            spacing: 2
            ScrollBar.vertical: ScrollBar { width: 5; policy: ScrollBar.AsNeeded }
        }
    }
}
