import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: dialog
    required property QtObject backend
    parent: Overlay.overlay
    anchors.centerIn: parent
    width: step === 0 ? parent.width - 64 : Math.min(740, parent.width - 64)
    height: Math.min(step === 0 ? 560 : 350 + activeMealTypes.length * 95 + (backend.menuBuildError ? 70 : 0), parent.height - 64)
    padding: 20
    modal: true
    closePolicy: Popup.CloseOnEscape
    title: step === 0 ? "Приёмы пищи на неделю" : "Проверенные и новые блюда"
    property int step: 0
    property var unratedCounts: [0, 0, 0, 0]
    onStepChanged: {
        if (step === 1) {
            unratedCounts = [0, 0, 0, 0]
            Qt.callLater(function() {
                for (var i = 0; i < qualityRepeater.count; ++i) qualityRepeater.itemAt(i).resetValue()
            })
        }
    }
    property string startDate: ""
    property var selection: []
    readonly property var dayNames: ["Суббота", "Воскресенье", "Понедельник", "Вторник", "Среда", "Четверг", "Пятница"]
    readonly property var mealNames: ["Завтрак", "Бранч", "Обед", "Ужин"]
    readonly property int selectedCount: {
        var count = 0
        for (var d = 0; d < selection.length; ++d)
            for (var m = 0; m < selection[d].length; ++m)
                if (selection[d][m]) ++count
        return count
    }
    readonly property var activeMealTypes: {
        var types = []
        for (var m = 0; m < 4; ++m) {
            var count = 0
            for (var d = 0; d < selection.length; ++d) if (selection[d][m]) ++count
            if (count) types.push({ slot: m, label: mealNames[m], count: count })
        }
        return types
    }
    function setUnrated(slot, count) {
        var next = unratedCounts.slice()
        next[slot] = count
        unratedCounts = next
    }
    signal menuReady()
    signal changeWeekRequested()

    function prepare(value) {
        backend.clearMenuBuildError()
        step = 0
        unratedCounts = [0, 0, 0, 0]
        startDate = value
        selection = backend.scheduleForWeek(value)
    }
    onClosed: backend.cancelMenuBuild()
    Connections {
        target: dialog.backend
        function onMenuBuilt() {
            if (!dialog.visible) return
            dialog.close()
            dialog.menuReady()
        }
    }
    function dayDate(index) {
        var parts = startDate.split("-")
        var value = new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]), 12)
        value.setDate(value.getDate() + index)
        return value
    }
    function setSelected(day, meal, checked) {
        var next = selection.map(function(flags) { return flags.slice() })
        next[day][meal] = checked
        selection = next
    }

    background: Rectangle { radius: 22; color: "#f8faf5"; border.color: "#dce5de" }
    header: ColumnLayout {
        spacing: 8
        RowLayout {
            Layout.fillWidth: true
            Layout.margins: 20
            ColumnLayout {
                spacing: 7
                Text { text: dialog.step === 0 ? "ШАГ 1  •  ПЛАН НЕДЕЛИ" : "ШАГ 2  •  ПОДБОР БЛЮД"; color: "#7b9076"; font.pixelSize: 11; font.letterSpacing: 1.2 }
                Text { text: dialog.title; color: "#233c31"; font.pixelSize: 24; font.weight: Font.DemiBold }
                Text {
                    text: dialog.startDate ? Qt.formatDate(dialog.dayDate(0), "dd.MM.yyyy") + " — " + Qt.formatDate(dialog.dayDate(6), "dd.MM.yyyy") : ""
                    color: "#71806f"
                    font.pixelSize: 14
                }
            }
            Item { Layout.fillWidth: true }
            ActionButton { text: "✕"; quiet: true; onClicked: dialog.close(); Accessible.name: "Закрыть выбор приёмов пищи" }
        }
    }
    contentItem: StackLayout {
      currentIndex: dialog.step
      ColumnLayout {
        spacing: 14
        Text {
            text: "Отметьте, какие приёмы пищи нужны."
            color: "#7b867d"
            font.pixelSize: 13
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
        }
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 10
            enabled: !dialog.backend.menuBuildBusy
            Repeater {
                model: dialog.selection.length
                delegate: Panel {
                    id: dayPanel
                    required property int index
                    Layout.fillWidth: true
                    Layout.preferredHeight: 300
                    Layout.maximumHeight: 300
                    Layout.alignment: Qt.AlignTop
                    Layout.minimumWidth: 0
                    Layout.preferredWidth: 1
                    radius: 14
                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 12
                        spacing: 10
                        Text {
                            text: dialog.dayNames[dayPanel.index]
                            Layout.fillWidth: true
                            color: "#2f513c"
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                            wrapMode: Text.WordWrap
                        }
                        Text {
                            text: Qt.formatDate(dialog.dayDate(dayPanel.index), "dd.MM")
                            color: "#8b9685"
                            font.pixelSize: 12
                        }
                        Rectangle { Layout.fillWidth: true; height: 1; color: "#e4eadd" }
                        Repeater {
                            model: dialog.mealNames
                            delegate: Button {
                                id: meal
                                required property int index
                                required property string modelData
                                checkable: true
                                checked: dialog.selection[dayPanel.index][index]
                                text: modelData
                                font.pixelSize: 14
                                Layout.fillWidth: true
                                Layout.preferredHeight: 40
                                Layout.minimumHeight: 40
                                Layout.maximumHeight: 40
                                onClicked: dialog.setSelected(dayPanel.index, index, checked)
                                Accessible.name: dialog.dayNames[dayPanel.index] + ": " + text
                                contentItem: Text {
                                    text: meal.text
                                    font: meal.font
                                    color: meal.checked ? "#255d3d" : "#68756b"
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                }
                                background: Rectangle {
                                    radius: 8
                                    color: meal.checked ? "#dfecd6" : meal.hovered ? "#eef2e9" : "#f7f8f5"
                                    border.color: meal.checked ? "#95b787" : "#e1e7dc"
                                    border.width: 1
                                }
                            }
                        }
                        Item { Layout.fillHeight: true; Layout.preferredHeight: 0 }
                    }
                }
            }
        }
    }
      ScrollView {
        id: qualityScroll
        clip: true
        rightPadding: 12
        contentWidth: availableWidth
        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
        ColumnLayout {
          width: qualityScroll.availableWidth
          spacing: 18
          Text {
            Layout.fillWidth: true
            text: "Для каждого приёма пищи выберите предпочтительную долю блюд с лайком и без оценки."
            color: "#35513b"; font.pixelSize: 13; wrapMode: Text.WordWrap
          }
          Repeater {
            id: qualityRepeater
            model: dialog.activeMealTypes
            delegate: ColumnLayout {
              id: qualityRow
              required property var modelData
              Layout.fillWidth: true
              spacing: 8
              function resetValue() { qualitySlider.value = modelData.count }
              RowLayout {
                Layout.fillWidth: true
                Text { text: qualityRow.modelData.label; color: "#233c31"; font.pixelSize: 16; font.weight: Font.DemiBold }
              }
              Slider {
                id: qualitySlider
                objectName: "qualitySlider_" + qualityRow.modelData.slot
                Layout.fillWidth: true
                from: 0; to: qualityRow.modelData.count; stepSize: 1
                value: qualityRow.modelData.count
                snapMode: Slider.SnapAlways
                enabled: !dialog.backend.menuBuildBusy
                onMoved: dialog.setUnrated(qualityRow.modelData.slot, qualityRow.modelData.count - Math.round(value))
                Accessible.name: qualityRow.modelData.label + ": доля блюд с лайком"
                background: Rectangle {
                  x: qualitySlider.leftPadding
                  y: qualitySlider.topPadding + qualitySlider.availableHeight / 2 - height / 2
                  width: qualitySlider.availableWidth; height: 10; radius: 5; color: "#e2e8dc"
                  Rectangle { width: qualitySlider.visualPosition * parent.width; height: parent.height; radius: 5; color: "#2c7a5e" }
                }
                handle: Rectangle {
                  x: qualitySlider.leftPadding + qualitySlider.visualPosition * (qualitySlider.availableWidth - width)
                  y: qualitySlider.topPadding + qualitySlider.availableHeight / 2 - height / 2
                  width: 22; height: 22; radius: 11; color: "white"; border.color: "#2c7a5e"; border.width: 2
                }
              }
              RowLayout {
                Layout.fillWidth: true
                Text { text: "Все без оценки"; color: "#8b9685"; font.pixelSize: 11 }
                Item { Layout.fillWidth: true }
                Text { text: "Все с лайком"; color: "#8b9685"; font.pixelSize: 11 }
              }
            }
          }
          Text {
            Layout.fillWidth: true
            text: "Блюда без оценки сначала берём из коллекции. Недостающее найдём на Food.ru и добавим ещё два рецепта для замены. Дизлайки исключены."
            color: "#7b867d"; font.pixelSize: 12; wrapMode: Text.WordWrap
          }
          Text {
            Layout.fillWidth: true
            text: "Если лайкнутых блюд недостаточно для допустимого расписания, добавим блюда без оценки из коллекции или поиска независимо от положения ползунка. Ужины остаются лёгкими, для бранча подходят завтраки."
            color: "#8b9685"; font.pixelSize: 11; wrapMode: Text.WordWrap
          }
          Text {
            Layout.fillWidth: true
            text: "Одно и то же блюдо — максимум два дня подряд в одном приёме пищи. Подбор учитывает переносы двухдневных блюд; допустимое расписание важнее предпочтений ползунков."
            color: "#8b9685"; font.pixelSize: 11; wrapMode: Text.WordWrap
          }
        }
      }
    }
    footer: Item {
        implicitHeight: footerColumn.implicitHeight + 32
        ColumnLayout {
            id: footerColumn
            anchors.fill: parent
            anchors.margins: 16
            spacing: 10
            Text {
                visible: dialog.backend.menuBuildBusy || dialog.backend.menuBuildError !== ""
                Layout.fillWidth: true
                text: dialog.backend.menuBuildBusy ? dialog.backend.menuBuildStatus : dialog.backend.menuBuildError
                color: dialog.backend.menuBuildBusy ? "#49754d" : "#bd5144"
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }
        RowLayout {
            Layout.fillWidth: true
            spacing: 14
            ActionButton {
                text: dialog.step === 0 ? "‹  Другая неделя" : "‹  Приёмы пищи"
                quiet: true
                enabled: !dialog.backend.menuBuildBusy
                onClicked: {
                    if (dialog.step === 1) { dialog.backend.clearMenuBuildError(); dialog.step = 0 }
                    else { dialog.close(); dialog.changeWeekRequested() }
                }
            }
            Item { Layout.fillWidth: true }
            Text { visible: dialog.step === 0; text: "Приёмов пищи: " + dialog.selectedCount; color: "#7b867d"; font.pixelSize: 12 }
            ActionButton { text: "Отмена"; onClicked: dialog.close() }
            ActionButton {
                text: dialog.backend.menuBuildBusy ? "Подбираем блюда…" : dialog.step === 0 ? "Далее →" : "Подобрать блюда →"
                primary: true
                enabled: dialog.selectedCount > 0 && !dialog.backend.menuBuildBusy
                onClicked: {
                    if (dialog.step === 0) { dialog.backend.clearMenuBuildError(); dialog.step = 1 }
                    else dialog.backend.buildWeek(dialog.startDate, JSON.stringify(dialog.selection), JSON.stringify(dialog.unratedCounts))
                }
            }
        }
        }
    }
}
