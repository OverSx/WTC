import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: dialog
    required property QtObject backend
    property var dish: ({})
    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(820, parent.width - 64)
    height: Math.min(600, parent.height - 64)
    padding: 24
    modal: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    onAboutToShow: portionCount.setValue(2)

    background: Rectangle {
        radius: 22
        color: "#f8faf5"
        border.color: "#dce5de"
    }
    header: Item {
        implicitHeight: headerColumn.implicitHeight + 44
        ColumnLayout {
            id: headerColumn
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 24
            spacing: 12
            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: "РЕЦЕПТ"
                    color: "#7b9076"
                    font.pixelSize: 11
                    font.letterSpacing: 1.4
                }
                Item { Layout.fillWidth: true }
                ActionButton {
                    text: "×"
                    quiet: true
                    implicitWidth: 30
                    implicitHeight: 30
                    leftPadding: 0
                    rightPadding: 0
                    font.pixelSize: 24
                    Accessible.name: "Закрыть рецепт"
                    onClicked: dialog.close()
                }
            }
            Text {
                Layout.fillWidth: true
                text: dialog.dish.title || "Рецепт"
                color: "#233c31"
                font.pixelSize: 26
                font.weight: Font.DemiBold
                wrapMode: Text.WordWrap
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 10
                Repeater {
                    model: [(dialog.dish.minutes || 0) + " мин приготовления", (dialog.dish.kcal || 0) + " ккал на порцию", (dialog.dish.menuDays || 1) === 2 ? "На 2 дня" : "На 1 день"]
                    delegate: Label {
                        required property string modelData
                        text: modelData
                        leftPadding: 12
                        rightPadding: 12
                        topPadding: 7
                        bottomPadding: 7
                        color: "#58724e"
                        font.pixelSize: 12
                        background: Rectangle { color: "#eaf0e3"; radius: 8 }
                    }
                }
                Item { Layout.fillWidth: true }
                RatingButton {
                    selected: (dialog.backend.recipeRatings[dialog.dish.id] || 0) === 1
                    onClicked: dialog.backend.rateRecipe(dialog.dish.id, 1)
                    Accessible.name: "Нравится рецепт"
                }
                RatingButton {
                    negative: true
                    selected: (dialog.backend.recipeRatings[dialog.dish.id] || 0) === -1
                    onClicked: dialog.backend.rateRecipe(dialog.dish.id, -1)
                    Accessible.name: "Не нравится рецепт"
                }
            }
        }
    }

    contentItem: RowLayout {
        spacing: 18
        Panel {
            Layout.preferredWidth: 260
            Layout.fillHeight: true
            color: "#edf2e7"
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 20
                spacing: 12
                Text {
                    text: "Ингредиенты"
                    color: "#2f513c"
                    font.pixelSize: 18
                    font.weight: Font.DemiBold
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    Text { text: "Порций"; color: "#83907c"; font.pixelSize: 12 }
                    NumberField {
                        id: portionCount
                        objectName: "recipePortionCount"
                        value: 2
                        minimum: 1
                        maximum: 1000
                        implicitHeight: 36
                        Layout.preferredWidth: 138
                        Accessible.name: "Количество порций"
                    }
                }
                Rectangle { Layout.fillWidth: true; height: 1; color: "#d7e2d0" }
                ScrollView {
                    id: ingredientsScroll
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    rightPadding: 14
                    contentWidth: availableWidth
                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                    Text {
                        width: ingredientsScroll.availableWidth
                        text: dialog.backend.ingredientsText(dialog.dish.id || "", portionCount.value)
                        color: "#35513b"
                        font.pixelSize: 14
                        lineHeight: 1.65
                        wrapMode: Text.WordWrap
                    }
                }
            }
        }
        Panel {
            Layout.fillWidth: true
            Layout.fillHeight: true
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 20
                spacing: 16
                Text {
                    text: "Как приготовить"
                    color: "#2f513c"
                    font.pixelSize: 18
                    font.weight: Font.DemiBold
                }
                Rectangle { Layout.fillWidth: true; height: 1; color: "#e3eadd" }
                ScrollView {
                    id: stepsScroll
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    rightPadding: 14
                    contentWidth: availableWidth
                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                    Text {
                        width: stepsScroll.availableWidth
                        text: (dialog.dish.steps || "").replace(/\n\s*\n/g, "\n")
                        color: "#3b5141"
                        font.pixelSize: 14
                        lineHeight: 1.25
                        wrapMode: Text.WordWrap
                    }
                }
            }
        }
    }
    footer: Item {
        implicitHeight: 76
        RowLayout {
            anchors.fill: parent
            anchors.margins: 20
            spacing: 20
            Text {
                Layout.fillWidth: true
                text: "Калорийность указана приблизительно, на одну порцию."
                color: "#8b9685"
                font.pixelSize: 11
                wrapMode: Text.WordWrap
            }
            ActionButton {
                visible: !!dialog.dish.sourceUrl
                text: "Food.ru ↗"
                quiet: true
                onClicked: Qt.openUrlExternally(dialog.dish.sourceUrl)
            }
            ActionButton { text: "Закрыть"; primary: true; onClicked: dialog.close() }
        }
    }
}
