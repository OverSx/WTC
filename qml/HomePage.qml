import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: page
    required property QtObject backend
    signal viewWeekRequested()
    signal buildWeekRequested()
    signal recipeRequested(var dish)

    RowLayout {
        anchors.top: parent.top
        anchors.bottom: homeActions.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottomMargin: 12
        anchors.leftMargin: 8
        anchors.rightMargin: 8
        spacing: 0

        Repeater {
            model: page.backend.homeDays
            delegate: Item {
                id: dayCard
                required property var modelData
                readonly property bool isToday: modelData.today
                Layout.fillWidth: true
                Layout.preferredWidth: isToday ? 1.22 : 1
                Layout.fillHeight: true
                z: isToday ? 2 : 1

                Rectangle {
                    anchors.fill: card
                    anchors.topMargin: dayCard.isToday ? 12 : 7
                    anchors.bottomMargin: dayCard.isToday ? -12 : -7
                    anchors.leftMargin: dayCard.isToday ? 7 : 3
                    anchors.rightMargin: dayCard.isToday ? -7 : -3
                    radius: 25
                    color: dayCard.isToday ? "#dce5d7" : "#e9ede3"
                    opacity: 0.65
                }

                Rectangle {
                    id: card
                    anchors.verticalCenter: parent.verticalCenter
                    x: dayCard.isToday ? -10 : 0
                    width: parent.width + (dayCard.isToday ? 20 : 0)
                    height: Math.min(parent.height - 50, dayCard.isToday ? 650 : 540)
                    radius: 23
                    color: dayCard.isToday ? "#ffffff" : "#eef1e9"
                    border.color: dayCard.isToday ? "#b9ceb4" : "#dce3d5"
                    border.width: 1
                    clip: true

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: dayCard.isToday ? 30 : 24
                        spacing: dayCard.isToday ? 28 : 23

                        Text {
                            Layout.fillWidth: true
                            Layout.topMargin: 9
                            text: dayCard.modelData.label + " • " + dayCard.modelData.weekday
                            color: dayCard.isToday ? "#27583e" : "#778271"
                            font.pixelSize: dayCard.isToday ? 22 : 17
                            font.weight: Font.DemiBold
                            wrapMode: Text.WordWrap
                        }

                        Rectangle { Layout.fillWidth: true; height: 1; color: dayCard.isToday ? "#e3ebdf" : "#dce3d5" }

                        ScrollView {
                            id: mealsScroll
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            contentWidth: availableWidth
                            clip: true

                            ColumnLayout {
                                width: mealsScroll.availableWidth
                                spacing: dayCard.isToday ? 31 : 25

                                Repeater {
                                    model: dayCard.modelData.meals
                                    delegate: ColumnLayout {
                                        id: mealItem
                                        required property var modelData
                                        Layout.fillWidth: true
                                        spacing: 9

                                        Text {
                                            text: mealItem.modelData.label
                                            color: dayCard.isToday ? "#71906a" : "#8c9785"
                                            font.pixelSize: 12
                                            font.weight: Font.DemiBold
                                            font.letterSpacing: 0.8
                                        }
                                        RowLayout {
                                            Layout.fillWidth: true
                                            spacing: 12
                                            Text {
                                                Layout.fillWidth: true
                                                Layout.minimumWidth: 0
                                                text: mealItem.modelData.title
                                                color: dayCard.isToday ? "#233e2f" : "#63705d"
                                                font.pixelSize: dayCard.isToday ? 23 : 19
                                                font.weight: dayCard.isToday ? Font.DemiBold : Font.Normal
                                                wrapMode: Text.WordWrap
                                                lineHeight: 1.15
                                            }
                                            ActionButton {
                                                objectName: "homeViewRecipeButton"
                                                visible: dayCard.isToday
                                                text: "Смотреть рецепт"
                                                primary: true
                                                Layout.alignment: Qt.AlignVCenter
                                                implicitHeight: 38
                                                font.pixelSize: 13
                                                leftPadding: 12; rightPadding: 12
                                                Accessible.name: "Смотреть рецепт: " + mealItem.modelData.title
                                                onClicked: page.recipeRequested(mealItem.modelData.dish)
                                            }
                                        }
                                        Text {
                                            Layout.fillWidth: true
                                            text: modelData.kcal + " ккал на порцию"
                                            color: "#939995"
                                            font.pixelSize: 11
                                            wrapMode: Text.WordWrap
                                        }
                                    }
                                }

                                Text {
                                    visible: dayCard.modelData.meals.length === 0
                                    text: "Меню пока не составлено"
                                    Layout.fillWidth: true
                                    wrapMode: Text.WordWrap
                                    color: "#8c9785"
                                    font.pixelSize: 16
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    RowLayout {
        id: homeActions
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 18
        spacing: 18

        ActionButton {
            text: "Посмотреть меню на всю неделю"
            implicitHeight: 48
            onClicked: page.viewWeekRequested()
        }
        ActionButton {
            text: "Собрать меню на неделю"
            implicitHeight: 48
            primary: true
            onClicked: page.buildWeekRequested()
        }
    }
}
