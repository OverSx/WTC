import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Panel {
    id: card
    required property var dish
    property color accent: "#eef2df"
    property int rating: 0
    property bool leftover: false
    property bool editingEnabled: true
    signal removeRequested()
    signal replaceRequested()
    signal detailsRequested()
    signal ratingRequested(int value)
    implicitHeight: 102
    radius: 10

    RowLayout {
        anchors.fill: parent
        anchors.margins: 10
        spacing: 8
        Rectangle {
            Layout.preferredWidth: 4
            Layout.fillHeight: true
            radius: 2
            color: card.accent
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 5
            Text {
                objectName: "mealTitle"
                text: card.dish.title || ""
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                Layout.minimumHeight: 32
                Layout.preferredHeight: 32
                Layout.maximumHeight: 32
                font.pixelSize: 13
                font.weight: Font.DemiBold
                color: "#263f34"
                lineHeightMode: Text.FixedHeight
                lineHeight: 16
                wrapMode: Text.WordWrap
                maximumLineCount: 2
                elide: Text.ElideRight
                TapHandler { onTapped: card.detailsRequested() }
            }
            Text {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                Layout.minimumHeight: 14
                Layout.preferredHeight: 14
                Layout.maximumHeight: 14
                text: (card.leftover ? "Со вчера" : (card.dish.minutes || 0) + " мин") + " · " + (card.dish.kcal || 0) + " ккал" + (!card.leftover && card.dish.menuDays === 2 ? " · на 2 дня" : "")
                font.pixelSize: card.dish.menuDays === 2 ? 10 : 11
                color: "#7b867d"
                elide: Text.ElideRight
            }
            RowLayout {
                Layout.alignment: Qt.AlignLeft
                Layout.leftMargin: -6
                Layout.minimumHeight: 20
                Layout.maximumHeight: 20
                spacing: 6
                ActionButton {
                    objectName: "replaceMealButton"
                    enabled: card.editingEnabled
                    text: "Заменить"
                    quiet: true
                    Layout.alignment: Qt.AlignLeft
                    Layout.preferredWidth: replaceLabel.implicitWidth + 12
                    Layout.maximumWidth: replaceLabel.implicitWidth + 12
                    implicitHeight: 20
                    Layout.minimumHeight: 20
                    Layout.maximumHeight: 20
                    leftPadding: 6
                    rightPadding: 6
                    font.pixelSize: 10
                    font.weight: Font.Normal
                    contentItem: Text {
                        id: replaceLabel
                        text: "Заменить"
                        font.pixelSize: 10
                        color: "#255a49"
                        horizontalAlignment: Text.AlignLeft
                        verticalAlignment: Text.AlignVCenter
                    }
                    onClicked: card.replaceRequested()
                    Accessible.name: "Заменить " + (card.dish.title || "блюдо")
                }
                ActionButton {
                    id: removeMealButton
                    objectName: "removeMealButton"
                    enabled: card.editingEnabled
                    text: "Убрать"
                    quiet: true
                    Layout.preferredWidth: removeLabel.implicitWidth + 12
                    Layout.maximumWidth: removeLabel.implicitWidth + 12
                    implicitHeight: 20
                    Layout.minimumHeight: 20
                    Layout.maximumHeight: 20
                    leftPadding: 6
                    rightPadding: 6
                    font.pixelSize: 10
                    font.weight: Font.Normal
                    contentItem: Text {
                        id: removeLabel
                        text: removeMealButton.text
                        font.pixelSize: 10
                        color: "#96534e"
                        horizontalAlignment: Text.AlignLeft
                        verticalAlignment: Text.AlignVCenter
                    }
                    Accessible.name: "Убрать приём пищи"
                    onClicked: card.removeRequested()
                }
            }
            Item { Layout.fillHeight: true }
        }
        ColumnLayout {
            Layout.alignment: Qt.AlignTop
            spacing: 7
            RatingButton {
                selected: card.rating === 1
                onClicked: card.ratingRequested(1)
                Accessible.name: "Нравится " + (card.dish.title || "блюдо")
            }
            RatingButton {
                negative: true
                selected: card.rating === -1
                onClicked: card.ratingRequested(-1)
                Accessible.name: "Не нравится " + (card.dish.title || "блюдо")
            }
        }
    }
}
