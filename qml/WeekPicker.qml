import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: picker
    required property QtObject backend
    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(500, parent.width - 48)
    height: Math.min(470, parent.height - 48)
    padding: 16
    modal: true
    title: "На какую неделю составить меню?"
    signal weekSelected(string startDate)
    property date selectedSaturday: addDays(saturdayOf(new Date()), 7)
    property date displayedMonth: selectedSaturday
    readonly property int weekRows: Math.ceil(((new Date(displayedMonth.getFullYear(), displayedMonth.getMonth(), 1).getDay() + 1) % 7
                                              + new Date(displayedMonth.getFullYear(), displayedMonth.getMonth() + 1, 0).getDate()) / 7)
    readonly property var monthNames: ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]

    function saturdayOf(value) {
        var result = new Date(value.getFullYear(), value.getMonth(), value.getDate(), 12)
        result.setDate(result.getDate() - (result.getDay() + 1) % 7)
        return result
    }
    function addDays(value, count) {
        var result = new Date(value.getFullYear(), value.getMonth(), value.getDate(), 12)
        result.setDate(result.getDate() + count)
        return result
    }
    function cellDate(index) {
        return addDays(saturdayOf(new Date(displayedMonth.getFullYear(), displayedMonth.getMonth(), 1, 12)), index)
    }
    function moveMonth(direction) {
        displayedMonth = new Date(displayedMonth.getFullYear(), displayedMonth.getMonth() + direction, 1, 12)
    }
    onAboutToShow: {
        selectedSaturday = addDays(saturdayOf(new Date()), 7)
        displayedMonth = new Date(selectedSaturday.getFullYear(), selectedSaturday.getMonth(), 1, 12)
    }

    background: Rectangle {
        radius: 20
        color: "#ffffff"
        border.color: "#dce5de"
    }
    header: Label {
        text: picker.title
        leftPadding: 20
        rightPadding: 20
        topPadding: 18
        bottomPadding: 8
        color: "#233c31"
        font.pixelSize: 18
        font.weight: Font.DemiBold
    }

    contentItem: ColumnLayout {
        spacing: 10
        RowLayout {
            Layout.fillWidth: true
            ActionButton { text: "‹"; quiet: true; onClicked: picker.moveMonth(-1); Accessible.name: "Предыдущий месяц" }
            Text {
                Layout.fillWidth: true
                text: picker.monthNames[picker.displayedMonth.getMonth()] + " " + picker.displayedMonth.getFullYear()
                horizontalAlignment: Text.AlignHCenter
                color: "#233c31"
                font.pixelSize: 16
                font.weight: Font.DemiBold
            }
            ActionButton { text: "›"; quiet: true; onClicked: picker.moveMonth(1); Accessible.name: "Следующий месяц" }
        }
        Item {
            id: monthGrid
            readonly property real dateCellWidth: Math.max(0, (width - 90) / 7)
            readonly property real weekRowHeight: Math.max(0, (height - 26) / picker.weekRows)
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            Layout.fillHeight: true
            Layout.minimumHeight: 26 + picker.weekRows * 30
            implicitHeight: 26 + picker.weekRows * 36
            Repeater {
                model: ["Сб", "Вс", "Пн", "Вт", "Ср", "Чт", "Пт"]
                delegate: Text {
                    required property int index
                    required property string modelData
                    text: modelData
                    x: 90 + index * monthGrid.dateCellWidth
                    y: 0
                    width: monthGrid.dateCellWidth - 3
                    height: 22
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    color: "#7b867d"
                    font.pixelSize: 12
                }
            }
            Repeater {
                model: picker.weekRows * 8
                delegate: Button {
                    id: day
                    required property int index
                    readonly property bool isWeekLabel: index % 8 === 0
                    readonly property int weekNumber: Math.floor(index / 8) + 1
                    readonly property date value: picker.cellDate(Math.floor(index / 8) * 7 + Math.max(0, index % 8 - 1))
                    readonly property bool inWeek: value >= picker.selectedSaturday && value <= picker.addDays(picker.selectedSaturday, 6)
                    readonly property bool inMonth: value.getMonth() === picker.displayedMonth.getMonth()
                    readonly property bool isToday: Qt.formatDate(value, "yyyy-MM-dd") === Qt.formatDate(new Date(), "yyyy-MM-dd")
                    readonly property bool hasMenu: picker.backend.plannedWeeks.indexOf(Qt.formatDate(picker.saturdayOf(value), "yyyy-MM-dd")) >= 0
                    x: isWeekLabel ? 0 : 90 + (index % 8 - 1) * monthGrid.dateCellWidth
                    y: 26 + Math.floor(index / 8) * monthGrid.weekRowHeight
                    width: isWeekLabel ? 82 : monthGrid.dateCellWidth - 3
                    height: monthGrid.weekRowHeight - 3
                    leftPadding: 0
                    rightPadding: 0
                    onClicked: picker.selectedSaturday = picker.saturdayOf(value)
                    Accessible.name: isWeekLabel ? "Неделя " + weekNumber : Qt.formatDate(value, "dd.MM.yyyy")
                    topPadding: 0
                    bottomPadding: 0
                    contentItem: Item {
                        Column {
                            anchors.centerIn: parent
                            spacing: 2
                            Text {
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: day.isWeekLabel ? "Неделя " + day.weekNumber : day.value.getDate()
                                color: day.inWeek ? "white" : day.isWeekLabel || day.inMonth ? "#233c31" : "#a9b0a7"
                                font.pixelSize: day.isWeekLabel ? 11 : 13
                                font.weight: day.isWeekLabel || day.isToday ? Font.DemiBold : Font.Normal
                            }
                            Text {
                                anchors.horizontalCenter: parent.horizontalCenter
                                visible: day.isWeekLabel
                                text: day.hasMenu ? "Меню составлено" : "Ещё нет меню"
                                color: !day.hasMenu ? (day.inWeek ? "#ffd2cd" : "#c7443a") : day.inWeek ? "#e0efe6" : "#2c7a5e"
                                font.pixelSize: 8
                            }
                        }
                    }
                    background: Rectangle {
                        radius: 7
                        color: day.inWeek ? "#2c7a5e" : day.hovered ? "#edf2e7" : "transparent"
                        border.width: day.isToday || day.activeFocus ? 1 : 0
                        border.color: "#9ab7a4"
                    }
                }
            }
        }
        Panel {
            Layout.fillWidth: true
            implicitHeight: 40
            color: "#edf2e7"
            Text {
                anchors.centerIn: parent
                text: Qt.formatDate(picker.selectedSaturday, "dd.MM.yyyy") + " — " + Qt.formatDate(picker.addDays(picker.selectedSaturday, 6), "dd.MM.yyyy")
                color: "#27583e"
                font.pixelSize: 14
                font.weight: Font.DemiBold
            }
        }
    }
    footer: DialogButtonBox {
        background: Rectangle { color: "transparent" }
        leftPadding: 16
        rightPadding: 16
        topPadding: 8
        bottomPadding: 16
        ActionButton { text: "Отмена"; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole; onClicked: picker.close() }
        ActionButton {
            text: "Составить меню"
            primary: true
            enabled: picker.backend.plannedWeeks.indexOf(Qt.formatDate(picker.selectedSaturday, "yyyy-MM-dd")) < 0
            disabledTextColor: "#708277"
            DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
            onClicked: picker.weekSelected(Qt.formatDate(picker.selectedSaturday, "yyyy-MM-dd"))
        }
    }
}
