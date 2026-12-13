import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: page
    required property QtObject backend
    clip: true
    contentWidth: availableWidth

    component InputField: TextField {
        id: input
        implicitHeight: 42
        padding: 12
        color: "#294332"
        placeholderTextColor: "#99a396"
        selectByMouse: true
        selectionColor: "#dfead6"
        selectedTextColor: "#294332"
        font.pixelSize: 14
        background: Rectangle { color: "white"; radius: 9; border.color: input.activeFocus ? "#8fb07e" : "#dce5d6" }
    }

    ColumnLayout {
        width: page.availableWidth
        spacing: 18
        Text {
            text: "Укажите количество человек, бюджет и страну для покупок."
            color: "#7b867d"
            font.pixelSize: 13
        }
        Panel {
            Layout.fillWidth: true
            implicitHeight: preferencesColumn.implicitHeight + 56
            ColumnLayout {
                id: preferencesColumn
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: 28
                spacing: 22
                Text { text: "За вашим столом"; color: "#233c31"; font.pixelSize: 22; font.weight: Font.DemiBold }
                RowLayout {
                    spacing: 40
                    ColumnLayout {
                        Text { text: "Количество человек"; color: "#7b867d"; font.pixelSize: 12 }
                        NumberField { id: people; minimum: 1; maximum: 8; value: page.backend.preferences.people }
                    }
                    ColumnLayout {
                        Text { text: "Бюджет на неделю, ₾"; color: "#7b867d"; font.pixelSize: 12 }
                        NumberField { id: budget; minimum: 50; maximum: 3000; stepSize: 25; value: page.backend.preferences.budget }
                    }
                }
                Rectangle { Layout.fillWidth: true; height: 1; color: "#e3e8e0" }
                Text { text: "Где покупаем продукты"; color: "#233c31"; font.pixelSize: 20; font.weight: Font.DemiBold }
                RowLayout {
                    spacing: 14
                    ChoiceBox {
                        id: country
                        Layout.preferredWidth: 260
                        model: page.backend.countryNames
                        currentIndex: Math.max(0, page.backend.countryNames.indexOf(page.backend.preferences.country))
                        Accessible.name: "Страна для покупок"
                    }
                    ActionButton { text: "+  Добавить новую страну"; onClicked: countryDialog.open() }
                }
                Text { text: "Магазины страны"; color: "#7b867d"; font.pixelSize: 12 }
                Flow {
                    Layout.fillWidth: true
                    spacing: 9
                    Repeater {
                        model: page.backend.storesForCountry(country.currentText)
                        delegate: Label {
                            required property string modelData
                            text: modelData
                            padding: 11
                            color: "#355a44"
                            font.pixelSize: 13
                            background: Rectangle { radius: 8; color: "#edf2e7" }
                        }
                    }
                }
                ActionButton {
                    visible: page.backend.discountsSource(country.currentText) !== ""
                    text: "Посмотреть скидки на eKalata  ↗"
                    onClicked: Qt.openUrlExternally(page.backend.discountsSource(country.currentText))
                }
                Text {
                    Layout.fillWidth: true
                    text: "Магазины определяются выбранной страной. Бюджет служит ориентиром; расчёты пока используют демонстрационные цены в ₾."
                    color: "#7b867d"
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                }
                ActionButton {
                    text: "Сохранить изменения"
                    primary: true
                    onClicked: { people.commit(); budget.commit(); page.backend.savePreferences(people.value, budget.value, country.currentText) }
                }
                Text {
                    text: "Изменения применяются при составлении новых меню. Уже собранные корзины сохраняются без пересчёта."
                    Layout.fillWidth: true
                    color: "#8b9685"
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }
            }
        }
    }

    Dialog {
        id: countryDialog
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(560, parent.width - 60)
        height: Math.min(560, parent.height - 60)
        modal: true
        padding: 20
        title: "Добавить новую страну"
        background: Rectangle { radius: 20; color: "#f8faf5"; border.color: "#dce5de" }
        header: Label { text: countryDialog.title; padding: 20; color: "#233c31"; font.pixelSize: 22; font.weight: Font.DemiBold }
        onAboutToShow: { countryName.text = ""; storeNames.text = ""; validation.text = "" }
        contentItem: ColumnLayout {
            spacing: 12
            Label { text: "Название страны"; color: "#355a44" }
            InputField { id: countryName; Layout.fillWidth: true; placeholderText: "Например, Армения" }
            Label { text: "Названия магазинов"; color: "#355a44" }
            Label { text: "По одному на строку или через запятую."; color: "#7b867d"; font.pixelSize: 12 }
            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                TextArea {
                    id: storeNames
                    placeholderText: "Магазин 1\nМагазин 2\nМагазин 3"
                    selectByMouse: true
                    wrapMode: TextEdit.Wrap
                    color: "#294332"
                    placeholderTextColor: "#99a396"
                    selectionColor: "#dfead6"
                    selectedTextColor: "#294332"
                    font.pixelSize: 14
                    padding: 12
                    background: Rectangle { radius: 9; color: "white"; border.color: storeNames.activeFocus ? "#8fb07e" : "#dce5d6" }
                }
            }
            Label { id: validation; Layout.fillWidth: true; wrapMode: Text.WordWrap; color: "#a65835"; font.pixelSize: 12 }
        }
        footer: DialogButtonBox {
            padding: 16
            background: Rectangle { color: "transparent" }
            ActionButton { text: "Отмена"; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole; onClicked: countryDialog.close() }
            ActionButton {
                text: "Добавить страну"; primary: true
                DialogButtonBox.buttonRole: DialogButtonBox.ActionRole
                onClicked: {
                    if (page.backend.addCountry(countryName.text, storeNames.text)) {
                        var normalized = countryName.text.trim().replace(/\s+/g, " ")
                        country.currentIndex = page.backend.countryNames.indexOf(normalized)
                        countryDialog.close()
                    } else {
                        validation.text = "Проверьте название страны и магазины. Страна не должна повторяться, список магазинов не может быть пустым."
                    }
                }
            }
        }
    }
}
