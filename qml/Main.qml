import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: window
    required property QtObject backend
    width: 1500
    height: 960
    minimumWidth: 1180
    minimumHeight: 720
    visible: true
    title: "WTC"
    color: "#f6f7f2"
    font.family: "Segoe UI"
    font.pixelSize: 14
    property int page: 0
    property var selectedRecipe: ({})
    property int deferredManualMeal: -1
    readonly property color ink: "#233c31"
    readonly property color muted: "#7b867d"

    function price(value) { return Number(value).toFixed(2) + " ₾" }
    function showRecipe(dish) { selectedRecipe = dish; recipeDialog.open() }
    function showToast(message, duration) {
        toastTimer.stop()
        toast.message = message
        toast.remainingMs = duration
        toast.countdownActive = true
        toast.open()
        toast.resumeCountdown()
    }

    component Caption: Text {
        color: window.muted
        font.pixelSize: 12
    }
    component Heading: Text {
        color: window.ink
        font.pixelSize: 22
        font.weight: Font.DemiBold
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0
        Rectangle {
            Layout.preferredWidth: 210
            Layout.minimumWidth: 210
            Layout.maximumWidth: 210
            Layout.fillHeight: true
            color: "#eef1e9"
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 22
                spacing: 12
                Item {
                    Layout.preferredHeight: 116
                    Layout.minimumHeight: 116
                    Layout.maximumHeight: 116
                }
                Repeater {
                    model: ["Главная", "Меню на неделю", "Мои рецепты", "Список покупок", "Настройки"]
                    delegate: Button {
                        required property int index
                        required property string modelData
                        Layout.fillWidth: true
                        implicitHeight: 46
                        Layout.minimumHeight: 46
                        Layout.maximumHeight: 46
                        text: modelData
                        onClicked: {
                            if (index === 1) backend.openCurrentWeek()
                            if (index === 3) backend.openShoppingWeek()
                            window.page = index
                        }
                        leftPadding: 10
                        rightPadding: 8
                        Accessible.name: modelData
                        contentItem: RowLayout {
                            spacing: 10
                            NavigationIcon {
                                pageIndex: index
                                strokeColor: window.page === index ? "#236044" : "#68756a"
                                Layout.preferredWidth: 20
                                Layout.preferredHeight: 20
                            }
                            Text {
                                Layout.fillWidth: true
                                text: modelData
                                color: window.page === index ? "#236044" : "#68756a"
                                font.pixelSize: 13
                                font.weight: window.page === index ? Font.DemiBold : Font.Normal
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                        background: Rectangle { radius: 9; color: window.page === index ? "#dce8d9" : parent.hovered ? "#e5eadf" : "transparent" }
                    }
                }
                Item { visible: window.backend.shoppingCalculations.length === 0; Layout.fillHeight: true }
                ScrollView {
                    id: calculationCardsScroll
                    objectName: "calculationCardsScroll"
                    visible: window.backend.shoppingCalculations.length > 0
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 0
                    Layout.minimumWidth: 0
                    Layout.maximumWidth: parent.width + 28
                    Layout.leftMargin: -14
                    Layout.rightMargin: -14
                    Layout.preferredHeight: calculationCards.implicitHeight
                    clip: true
                    contentWidth: availableWidth
                    contentHeight: Math.max(availableHeight, calculationCards.implicitHeight)
                    rightPadding: 6
                    property int calculationCount: window.backend.shoppingCalculations.length
                    property int previousCalculationCount: 0
                    onCalculationCountChanged: {
                        if (calculationCount > previousCalculationCount) Qt.callLater(scrollToNewest)
                        previousCalculationCount = calculationCount
                    }
                    function scrollToNewest() {
                        if (contentItem && contentItem.contentY !== undefined)
                            contentItem.contentY = Math.max(0, contentHeight - availableHeight)
                    }
                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                    ColumnLayout {
                        id: calculationCards
                        y: Math.max(0, calculationCardsScroll.availableHeight - implicitHeight)
                        width: calculationCardsScroll.availableWidth
                        spacing: 10
                        Repeater {
                            model: window.backend.shoppingCalculations
                            delegate: Rectangle {
                                required property var modelData
                                objectName: "shoppingProgressNotice"
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                Layout.maximumWidth: parent.width
                                implicitHeight: shoppingProgressContent.implicitHeight + 28
                                radius: 12
                                color: "#315b48"
                                ColumnLayout {
                                    id: shoppingProgressContent
                                    anchors.fill: parent; anchors.margins: 14; spacing: 10
                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: 4
                                        Text { Layout.fillWidth: true; Layout.minimumWidth: 0; text: "Расчёт стоимости"; color: "#f4f8f1"; font.pixelSize: 12; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
                                        Text { text: Math.round(modelData.progress * 100) + "%"; color: "#d1e8c2"; font.pixelSize: 12; font.weight: Font.DemiBold }
                                    }
                                    Text { objectName: "calculationWeekLabel"; Layout.fillWidth: true; text: modelData.weekLabel; color: "#e2eee5"; font.pixelSize: 13; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
                                    ProgressBar {
                                        id: globalShoppingProgress
                                        Layout.fillWidth: true
                                        value: modelData.progress
                                        background: Rectangle { implicitHeight: 6; radius: 3; color: "#507360" }
                                        contentItem: Item {
                                            implicitHeight: 6
                                            Rectangle { width: globalShoppingProgress.visualPosition * parent.width; height: parent.height; radius: 3; color: "#b8d7a4" }
                                        }
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        text: "Обработано: " + modelData.processed + " из " + modelData.total
                                        color: "#edf4e9"
                                        font.pixelSize: 11
                                    }
                                    Text { Layout.fillWidth: true; text: "Осталось: " + (modelData.total - modelData.processed); color: "#c9d9cf"; font.pixelSize: 11 }
                                    Text {
                                        objectName: "shoppingProductStatus"
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                        Layout.minimumHeight: 32
                                        Layout.preferredHeight: 32
                                        Layout.maximumHeight: 32
                                        text: modelData.status
                                        color: "#c9d9cf"
                                        font.pixelSize: 11
                                        lineHeightMode: Text.FixedHeight
                                        lineHeight: 16
                                        wrapMode: Text.WordWrap
                                        maximumLineCount: 2
                                        elide: Text.ElideRight
                                    }
                                    Button {
                                        id: stopShoppingCalculation
                                        objectName: "stopShoppingCalculation"
                                        Layout.fillWidth: true
                                        text: "Остановить"
                                        implicitHeight: 34
                                        padding: 7
                                        onClicked: window.backend.cancelShopping(modelData.week)
                                        contentItem: Text { text: stopShoppingCalculation.text; color: "#f4f8f1"; font.pixelSize: 11; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                                        background: Rectangle { color: stopShoppingCalculation.down ? "#914d48" : stopShoppingCalculation.hovered ? "#a85b55" : "#b96861"; radius: 7; border.color: "#a85b55" }
                                    }
                                }
                            }
                        }
                    }
                }
                Image {
                    objectName: "sidebarLogo"
                    source: "../assets/branding/wtc_with_name.png"
                    fillMode: Image.PreserveAspectFit
                    smooth: true
                    mipmap: true
                    Layout.alignment: Qt.AlignHCenter
                    Layout.preferredWidth: 116
                    Layout.preferredHeight: 116
                    Layout.minimumHeight: 116
                    Layout.maximumHeight: 116
                    Accessible.role: Accessible.Graphic
                    Accessible.name: "WTC"
                }
                Caption { text: "РЕЛИЗ  /  1.0"; font.pixelSize: 10; Layout.topMargin: 14 }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumWidth: window.page === 3 ? 0 : -1
            Layout.margins: 28
            spacing: 20
            RowLayout {
                visible: window.page !== 3
                Layout.fillWidth: true
                Layout.topMargin: window.page === 0 ? 20 : 0
                ColumnLayout {
                    Layout.fillWidth: window.page === 0
                    spacing: 5
                    Caption { visible: window.page !== 0 && window.page !== 1 && window.page !== 2; text: "ПЛАНИРУЕМ С УДОВОЛЬСТВИЕМ"; font.pixelSize: 10; font.letterSpacing: 1.8 }
                    Heading { Layout.fillWidth: window.page === 0; horizontalAlignment: window.page === 0 ? Text.AlignHCenter : Text.AlignLeft; text: ["Неделя " + backend.homeWeekLabel, "Ваше меню на неделю", "Коллекция рецептов", "Всё для вашей недели", "Настройки"][window.page]; font.pixelSize: 29 }
                }
                Item { visible: window.page !== 0 && window.page !== 1 && window.page !== 2; Layout.fillWidth: true }
                Rectangle {
                    visible: window.page !== 0 && window.page !== 1 && window.page !== 2
                    color: "#fff0d9"; radius: 16; implicitWidth: 118; implicitHeight: 30
                    Text { anchors.centerIn: parent; text: "WTC"; color: "#926728"; font.pixelSize: 11 }
                }
            }

            StackLayout {
                currentIndex: window.page
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: window.page === 3 ? 0 : -1

                HomePage {
                    backend: window.backend
                    onRecipeRequested: function(dish) { window.showRecipe(dish) }
                    onViewWeekRequested: { backend.openCurrentWeek(); window.page = 1 }
                    onBuildWeekRequested: weekPicker.open()
                }

                // WEEKLY PLAN
                ColumnLayout {
                    spacing: 16
                    ActionButton {
                        visible: window.width < 1400 && backend.currentWeekHasMenu
                        Layout.alignment: Qt.AlignRight
                        text: !backend.menuConfirmed ? "Подтвердить меню" : backend.shoppingBusy ? "Расчёт…" : "Рассчитать стоимость продуктов"
                        enabled: backend.menuConfirmed ? backend.shoppingCanCalculate : backend.currentWeekHasMenu
                        onClicked: backend.menuConfirmed ? backend.calculateShopping() : backend.confirmMenu()
                    }
                    Panel {
                        Layout.fillWidth: true
                        implicitHeight: 73
                        Item {
                            anchors.fill: parent
                            anchors.margins: 14
                            RowLayout {
                                anchors.centerIn: parent
                                spacing: 10
                                ActionButton { text: "‹"; quiet: true; onClicked: backend.shiftWeek(-1) }
                                Text { text: backend.weekLabel; color: window.ink; font.pixelSize: 16; font.weight: Font.DemiBold }
                                ActionButton { text: "›"; quiet: true; onClicked: backend.shiftWeek(1) }
                            }
                            RowLayout {
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 14
                                Caption {
                                    text: backend.planPreferences.people + " чел.  ·  " + backend.planPreferences.country
                                    font.pixelSize: 10
                                    color: "#929c94"
                                }
                                ActionButton {
                                    text: backend.currentWeekHasMenu ? "Сбросить меню" : "Составить меню"
                                    primary: !backend.currentWeekHasMenu
                                    implicitHeight: 38
                                    onClicked: {
                                        if (backend.currentWeekHasMenu) backend.resetCurrentWeek()
                                        else {
                                            mealSchedule.prepare(backend.currentWeekStart)
                                            mealSchedule.open()
                                        }
                                    }
                                }
                            }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        spacing: 20
                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            spacing: 9
                            Caption { text: backend.currentWeekHasMenu ? (backend.menuConfirmed ? "Меню подтверждено. Список продуктов собран; стоимость можно рассчитать отдельно." : "Проверьте блюда, замените неподходящие и нажмите «Подтвердить меню», чтобы собрать список продуктов.") : "Меню на эту неделю ещё не составлено. Нажмите «Составить меню», чтобы выбрать приёмы пищи."; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                            RowLayout {
                                visible: backend.mealSearchBusy
                                Layout.fillWidth: true
                                Caption { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: backend.mealEditStatus }
                                ActionButton { text: "Остановить поиск"; quiet: true; onClicked: backend.cancelMealSearch() }
                            }
                            ScrollView {
                                id: weekScroll
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Layout.alignment: Qt.AlignTop
                                Layout.maximumHeight: weekRows.implicitHeight > 0 && weekDays.count > 0
                                    ? (weekRows.implicitHeight - weekRows.spacing * (weekDays.count - 1)) / weekDays.count * Math.min(5, weekDays.count)
                                      + weekRows.spacing * (Math.min(5, weekDays.count) - 1)
                                    : Infinity
                                Layout.rightMargin: -10
                                rightPadding: 18
                                clip: true
                                contentWidth: availableWidth
                                ScrollBar.vertical: ScrollBar {
                                    parent: weekScroll
                                    x: weekScroll.width - width
                                    y: weekScroll.topPadding
                                    width: 6
                                    height: weekScroll.availableHeight
                                    policy: ScrollBar.AsNeeded
                                }
                                ColumnLayout {
                                    id: weekRows
                                    width: weekScroll.availableWidth
                                    spacing: 9
                                    Repeater {
                                        id: weekDays
                                        model: backend.days
                                        delegate: RowLayout {
                                            id: dayRow
                                            required property var modelData
                                            required property int index
                                            Layout.fillWidth: true
                                            spacing: 9
                                            ColumnLayout {
                                                Layout.preferredWidth: 115
                                                spacing: 5
                                                Text { text: dayRow.modelData.name; font.pixelSize: 12; font.weight: Font.DemiBold; color: window.ink }
                                                Caption { text: dayRow.modelData.date + "  ·  приёмов: " + dayRow.modelData.count; font.pixelSize: 10 }
                                                Caption { text: dayRow.modelData.kcal + " ккал на человека"; font.pixelSize: 10 }
                                            }
                                            Repeater {
                                                model: dayRow.modelData.meals
                                                delegate: ColumnLayout {
                                                    id: mealSlot
                                                    required property var modelData
                                                    required property int index
                                                    Layout.fillWidth: true
                                                    Layout.preferredWidth: 1
                                                    spacing: 7
                                                    Caption {
                                                        Layout.fillWidth: true
                                                        text: mealSlot.modelData.label
                                                        font.pixelSize: 12
                                                    }
                                                    MealCard {
                                                        Layout.fillWidth: true
                                                        visible: mealSlot.modelData.enabled
                                                        dish: mealSlot.modelData.dish
                                                        leftover: mealSlot.modelData.leftover
                                                        editingEnabled: !backend.mealEditBusy
                                                        rating: backend.recipeRatings[mealSlot.modelData.dish.id] || 0
                                                        accent: ["#dbdfa9", "#e3c7d6", "#c3d9c2", "#efcfac"][mealSlot.index]
                                                        onReplaceRequested: backend.replaceMeal(dayRow.index, mealSlot.index)
                                                        onRemoveRequested: backend.removeMeal(dayRow.index, mealSlot.index)
                                                        onRatingRequested: function(value) { backend.rateRecipe(mealSlot.modelData.dish.id, value) }
                                                        onDetailsRequested: window.showRecipe(mealSlot.modelData.dish)
                                                    }
                                                    Panel {
                                                        Layout.fillWidth: true
                                                        implicitHeight: 102
                                                        visible: !mealSlot.modelData.enabled
                                                        color: "#f0f2ed"
                                                        radius: 10
                                                        Column {
                                                            anchors.centerIn: parent
                                                            spacing: 8
                                                            Text { text: "Не запланирован"; font.pixelSize: 11; color: "#99a297" }
                                                            Button {
                                                                id: addMealButton
                                                                objectName: "addMealButton"
                                                                anchors.horizontalCenter: parent.horizontalCenter
                                                                width: 26; height: 26
                                                                padding: 0
                                                                enabled: backend.currentWeekHasMenu && !backend.mealEditBusy
                                                                Accessible.name: "Добавить приём пищи"
                                                                contentItem: Item {
                                                                    Rectangle { anchors.centerIn: parent; width: 10; height: 1.5; radius: 0.75; color: "#6b8b73"; antialiasing: true }
                                                                    Rectangle { anchors.centerIn: parent; width: 1.5; height: 10; radius: 0.75; color: "#6b8b73"; antialiasing: true }
                                                                }
                                                                background: Rectangle { radius: 7; color: addMealButton.hovered ? "#e0e9dc" : "#f8faf6"; border.color: "#cbdacb" }
                                                                onClicked: backend.requestMealRecipe(dayRow.index, mealSlot.index)
                                                            }
                                                        }
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                            Item {
                                Layout.fillHeight: true
                                Layout.minimumHeight: 0
                                Layout.preferredHeight: 0
                            }
                            Caption { text: "Калорийность блюд приблизительная, на человека."; font.pixelSize: 10; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                        }
                        Panel {
                            visible: window.width >= 1400
                            Layout.preferredWidth: 260
                            Layout.fillHeight: true
                            color: "#edf2e7"
                            ColumnLayout {
                                id: unconfirmedMenuSummary
                                visible: backend.currentWeekHasMenu && !backend.menuConfirmed
                                anchors.top: parent.top
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.margins: 20
                                spacing: 17
                                readonly property var mealCounts: {
                                    var counts = [0, 0, 0, 0]
                                    var days = backend.days
                                    for (var d = 0; d < days.length; ++d) {
                                        for (var m = 0; m < days[d].meals.length; ++m) {
                                            if (days[d].meals[m].dish.id) counts[m]++
                                        }
                                    }
                                    return counts
                                }
                                Item {
                                    Layout.fillWidth: true
                                    implicitHeight: 132
                                    Layout.minimumHeight: 132
                                    Layout.maximumHeight: 132
                                    ColumnLayout {
                                        id: unconfirmedMealStats
                                        anchors.top: parent.top
                                        anchors.left: parent.left
                                        anchors.right: parent.right
                                        spacing: 4
                                        TextMetrics {
                                            id: mealSummaryLabelMetrics
                                            text: "Приемов пищи"
                                            font.family: window.font.family
                                            font.pixelSize: 16
                                            font.weight: Font.DemiBold
                                        }
                                        Repeater {
                                            model: [
                                                { icon: "", label: "Приемов пищи", count: backend.dishCount },
                                                { icon: "🍳", label: "Завтраков", count: unconfirmedMenuSummary.mealCounts[0] },
                                                { icon: "🥐", label: "Бранчей", count: unconfirmedMenuSummary.mealCounts[1] },
                                                { icon: "🍲", label: "Обедов", count: unconfirmedMenuSummary.mealCounts[2] },
                                                { icon: "🥗", label: "Ужинов", count: unconfirmedMenuSummary.mealCounts[3] }
                                            ]
                                            delegate: RowLayout {
                                                required property var modelData
                                                required property int index
                                                Layout.preferredWidth: mealSummaryLabelMetrics.advanceWidth + 12 + 28
                                                Layout.maximumWidth: Layout.preferredWidth
                                                Layout.preferredHeight: 22
                                                Layout.maximumHeight: 22
                                                spacing: 8
                                                Text {
                                                    Layout.preferredWidth: 24
                                                    Layout.minimumWidth: 24
                                                    Layout.maximumWidth: 24
                                                    visible: index !== 0
                                                    text: modelData.icon
                                                    font.family: "Segoe UI Emoji"
                                                    font.pixelSize: 18
                                                    horizontalAlignment: Text.AlignHCenter
                                                }
                                                Caption {
                                                    Layout.fillWidth: true
                                                    text: modelData.label
                                                    font.pixelSize: index === 0 ? 16 : 14
                                                    color: window.ink
                                                    font.weight: index === 0 ? Font.DemiBold : Font.Normal
                                                }
                                                Text {
                                                    Layout.preferredWidth: 28
                                                    Layout.minimumWidth: 28
                                                    Layout.maximumWidth: 28
                                                    text: modelData.count
                                                    font.pixelSize: index === 0 ? 16 : 14
                                                    color: window.ink
                                                    font.weight: index === 0 ? Font.DemiBold : Font.Normal
                                                    horizontalAlignment: Text.AlignLeft
                                                }
                                            }
                                        }
                                    }
                                }
                                ActionButton {
                                    objectName: "weeklyConfirmMenuAction"
                                    Layout.fillWidth: true
                                    text: "Подтвердить меню"
                                    implicitHeight: 54
                                    primary: true
                                    onClicked: backend.confirmMenu()
                                }
                            }
                            ColumnLayout {
                                visible: backend.currentWeekHasMenu && backend.menuConfirmed
                                anchors.fill: parent; anchors.margins: 20; spacing: 17
                                ColumnLayout {
                                    visible: backend.shoppingBusy
                                    Layout.fillWidth: true
                                    spacing: 12
                                    Text {
                                        Layout.fillWidth: true
                                        text: "Идет расчет стоимости корзины..."
                                        color: window.ink
                                        font.pixelSize: 14
                                        font.weight: Font.DemiBold
                                        wrapMode: Text.WordWrap
                                    }
                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: 10
                                        ProgressBar {
                                            id: weeklyCalculationProgress
                                            Layout.fillWidth: true
                                            value: backend.shoppingProgress
                                            background: Rectangle { implicitHeight: 6; radius: 3; color: "#d5e1ce" }
                                            contentItem: Item {
                                                implicitHeight: 6
                                                Rectangle { width: weeklyCalculationProgress.visualPosition * parent.width; height: parent.height; radius: 3; color: "#2c7a5e" }
                                            }
                                        }
                                        Text { text: Math.round(backend.shoppingProgress * 100) + "%"; color: window.ink; font.pixelSize: 12; font.weight: Font.DemiBold }
                                    }
                                    Caption { text: "Обработано: " + backend.shoppingProcessedProducts + " из " + backend.shoppingTotalProducts; color: window.ink }
                                    Caption { text: "Осталось: " + (backend.shoppingTotalProducts - backend.shoppingProcessedProducts); color: window.ink }
                                    Caption { Layout.fillWidth: true; text: backend.shoppingStatus; wrapMode: Text.WordWrap; color: window.ink }
                                    ActionButton {
                                        id: weeklyStopCalculation
                                    primary: true
                                        Layout.fillWidth: true
                                        text: "Остановить"
                                        implicitHeight: 38
                                        onClicked: backend.cancelShopping()
                                        background: Rectangle {
                                            radius: 9
                                            color: weeklyStopCalculation.down ? "#914d48" : weeklyStopCalculation.hovered ? "#a85b55" : "#b96861"
                                            border.color: "#a85b55"
                                            border.width: 1
                                        }
                                    }
                                }
                                Item {
                                    visible: !backend.shoppingBusy
                                    Layout.fillWidth: true
                                    implicitHeight: 132
                                    Layout.minimumHeight: 132
                                    Layout.maximumHeight: 132
                                    ColumnLayout {
                                        id: confirmedTotals
                                        anchors.top: parent.top
                                        anchors.left: parent.left
                                        anchors.right: parent.right
                                        spacing: 17
                                        Caption { text: "Сумма"; font.pixelSize: 16; font.weight: Font.DemiBold; color: window.ink }
                                        Heading { text: backend.shoppingReady ? window.price(backend.total) : "—"; font.pixelSize: 32 }
                                        Text {
                                            Layout.fillWidth: true
                                            visible: backend.shoppingReady
                                            wrapMode: Text.WordWrap
                                            text: backend.unpricedCount ? "Полная стоимость пока неизвестна" : backend.total > backend.planPreferences.budget ? "Выше бюджета на " + window.price(backend.total - backend.planPreferences.budget) : "В пределах бюджета " + window.price(backend.planPreferences.budget)
                                            color: backend.unpricedCount ? "#a6605c" : backend.total > backend.planPreferences.budget ? "#aa6836" : "#49754d"
                                            font.pixelSize: 12
                                        }
                                    }
                                }
                                ActionButton {
                                    objectName: "weeklyShoppingAction"
                                    visible: !backend.shoppingBusy
                                    Layout.fillWidth: true
                                    text: !backend.menuConfirmed ? "Подтвердить меню" : backend.shoppingBusy ? "Расчёт…" : backend.shoppingReady ? "Пересчитать стоимость" : "Рассчитать стоимость\nпродуктов"
                                    implicitHeight: 54
                                    primary: true
                                    enabled: backend.menuConfirmed ? backend.shoppingCanCalculate : backend.currentWeekHasMenu
                                    onClicked: backend.menuConfirmed ? backend.calculateShopping() : backend.confirmMenu()
                                }
                                ColumnLayout {
                                    visible: !backend.shoppingBusy
                                    Layout.fillWidth: true
                                    spacing: 6
                                    Caption { text: "Приемов пищи: " + backend.dishCount }
                                    Caption { text: "Продуктов: " + backend.shopping.length + " • Без цены: " + backend.unpricedCount }
                                }
                                Rectangle { Layout.fillWidth: true; height: 1; color: "#d8e2d0" }
                                Text { visible: backend.shoppingReady; text: "Распределение по магазинам"; color: window.ink; font.pixelSize: 12; font.weight: Font.DemiBold }
                                ScrollView {
                                    id: storeSummary
                                    visible: backend.shoppingReady
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    Layout.maximumHeight: storeRows.implicitHeight > 0 && storeItems.count > 0
                                        ? (storeRows.implicitHeight - storeRows.spacing * (storeItems.count - 1)) / storeItems.count * Math.min(6, storeItems.count)
                                          + storeRows.spacing * (Math.min(6, storeItems.count) - 1)
                                        : Infinity
                                    Layout.rightMargin: -10
                                    rightPadding: 18
                                    clip: true
                                    contentWidth: availableWidth
                                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                                    ScrollBar.vertical: ScrollBar {
                                        parent: storeSummary
                                        x: storeSummary.width - width
                                        y: storeSummary.topPadding
                                        width: 6
                                        height: storeSummary.availableHeight
                                        policy: ScrollBar.AsNeeded
                                    }
                                    ColumnLayout {
                                        id: storeRows
                                        width: storeSummary.availableWidth
                                        spacing: 12
                                        Repeater {
                                            id: storeItems
                                            model: backend.storeTotals.filter(function(store) { return store.count > 0 }).sort(function(a, b) { return b.selected - a.selected })
                                            delegate: RowLayout {
                                                required property var modelData
                                                Layout.fillWidth: true
                                                ColumnLayout {
                                                    Layout.fillWidth: true
                                                    Layout.minimumWidth: 0
                                                    Text { text: modelData.name; color: window.ink; font.pixelSize: 13; elide: Text.ElideRight; Layout.fillWidth: true; Layout.minimumWidth: 0 }
                                                    Caption { text: modelData.count + " позиций"; font.pixelSize: 10 }
                                                }
                                                Text { text: window.price(modelData.selected); color: window.ink; font.pixelSize: 13; font.weight: Font.DemiBold }
                                            }
                                        }
                                    }
                                }
                                Item { visible: !backend.shoppingReady; Layout.fillHeight: true }
                                Rectangle { Layout.fillWidth: true; height: 1; color: "#d8e2d0" }
                                Text {
                                    visible: backend.shoppingReady
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0
                                    text: "Выгода с учетом скидок " + window.price(backend.savings)
                                    color: "#2c7a5e"
                                    font.pixelSize: 12
                                    minimumPixelSize: 8
                                    fontSizeMode: Text.HorizontalFit
                                    maximumLineCount: 1
                                    font.weight: Font.DemiBold
                                }
                                ActionButton { Layout.fillWidth: true; text: "Открыть список  →"; enabled: backend.shopping.length > 0; onClicked: window.page = 3 }
                            }
                        }
                    }
                }

                // RECIPE COLLECTION
                ColumnLayout {
                    spacing: 18
                    RowLayout {
                        Layout.fillWidth: true
                        Caption { text: "Рецептов в коллекции: " + backend.recipes.length }
                        Item { Layout.fillWidth: true }
                        Repeater {
                            model: ["Завтрак", "Бранч", "Обед", "Ужин"]
                            delegate: ActionButton {
                                required property int index
                                required property string modelData
                                text: modelData
                                checkable: true
                                checked: window.backend.recipeMealFilters[index]
                                implicitHeight: 36
                                leftPadding: 12; rightPadding: 12
                                font.pixelSize: 12
                                onClicked: window.backend.setRecipeMealFilter(index, checked)
                                background: Rectangle {
                                    radius: 9
                                    color: parent.checked ? "#dfecd6" : parent.hovered ? "#eef2e9" : "white"
                                    border.color: parent.checked ? "#95b787" : "#dce5de"
                                }
                            }
                        }
                        ActionButton { text: "Добавить рецепт +"; primary: true; onClicked: addRecipeDialog.createRecipe() }
                    }
                    ScrollView {
                        id: recipeScroll
                        Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                        contentWidth: availableWidth
                        rightPadding: 12
                        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                        Grid {
                            id: recipeGrid
                            width: recipeScroll.availableWidth
                            columns: 4
                            columnSpacing: 14; rowSpacing: 14
                            Repeater {
                                model: backend.filteredRecipes
                                delegate: Panel {
                                    required property var modelData
                                    width: (recipeGrid.width - recipeGrid.columnSpacing * (recipeGrid.columns - 1)) / recipeGrid.columns
                                    height: 165
                                    ColumnLayout {
                                        anchors.fill: parent; anchors.margins: 18; spacing: 12
                                        RowLayout {
                                            Layout.fillWidth: true
                                            spacing: 14
                                            ColumnLayout {
                                                Layout.fillWidth: true
                                                Layout.minimumWidth: 0
                                                spacing: 12
                                                Caption {
                                                    Layout.fillWidth: true
                                                    text: ["ЗАВТРАК", "ОБЕД", "УЖИН", "БРАНЧ"][modelData.meal]
                                                        + (modelData.menuDays === 2 ? " · На 2 дня" : "")
                                                        + (modelData.sourceRating ? " · Food.ru " + Number(modelData.sourceRating).toFixed(1) + " ★" : "")
                                                    color: "#658563"; font.pixelSize: 10; font.letterSpacing: 1.2
                                                    wrapMode: Text.WordWrap
                                                }
                                                Text { text: modelData.title; Layout.fillWidth: true; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; font.pixelSize: 17; font.weight: Font.DemiBold; color: window.ink }
                                            }
                                            ColumnLayout {
                                                Layout.alignment: Qt.AlignTop
                                                spacing: 7
                                                RatingButton {
                                                    selected: (backend.recipeRatings[modelData.id] || 0) === 1
                                                    onClicked: backend.rateRecipe(modelData.id, 1)
                                                    Accessible.name: "Нравится " + modelData.title
                                                }
                                                RatingButton {
                                                    negative: true
                                                    selected: (backend.recipeRatings[modelData.id] || 0) === -1
                                                    onClicked: backend.rateRecipe(modelData.id, -1)
                                                    Accessible.name: "Не нравится " + modelData.title
                                                }
                                            }
                                        }
                                        Item { Layout.fillHeight: true }
                                        RowLayout {
                                            Layout.fillWidth: true
                                            spacing: 4
                                            Caption { text: modelData.minutes + " мин · " + modelData.kcal + " ккал"; font.pixelSize: 11 }
                                            Item { Layout.fillWidth: true }
                                            ActionButton { text: "Редактировать"; quiet: true; font.pixelSize: 11; implicitHeight: 30; leftPadding: 4; rightPadding: 4; onClicked: addRecipeDialog.editRecipe(modelData.id) }
                                            ActionButton { text: "Смотреть →"; quiet: true; font.pixelSize: 11; implicitHeight: 30; leftPadding: 4; rightPadding: 4; onClicked: window.showRecipe(modelData) }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // SHOPPING LIST
                ColumnLayout {
                    Layout.minimumWidth: 0
                    spacing: 12
                    Heading { objectName: "shoppingPageTitle"; Layout.alignment: Qt.AlignHCenter; text: "Список продуктов"; font.pixelSize: 29 }
                    Panel {
                        Layout.fillWidth: true
                        implicitHeight: 58
                        RowLayout {
                            id: shoppingHeader
                            objectName: "shoppingHeaderRow"
                            readonly property bool compact: width < 1000
                            anchors.fill: parent
                            anchors.leftMargin: 12
                            anchors.rightMargin: 12
                            spacing: compact ? 8 : 12
                            RowLayout {
                                spacing: 4
                                ActionButton { objectName: "shoppingPreviousWeek"; text: "‹"; quiet: true; implicitWidth: 28; implicitHeight: 34; leftPadding: 6; rightPadding: 6; onClicked: backend.shiftWeek(-1) }
                                Text { objectName: "shoppingWeekLabel"; text: backend.weekLabel; color: window.ink; font.pixelSize: shoppingHeader.compact ? 11 : 14; font.weight: Font.DemiBold }
                                ActionButton { objectName: "shoppingNextWeek"; text: "›"; quiet: true; implicitWidth: 28; implicitHeight: 34; leftPadding: 6; rightPadding: 6; onClicked: backend.shiftWeek(1) }
                            }
                            Caption { text: backend.planPreferences.people + " чел. · " + backend.planPreferences.country; font.pixelSize: shoppingHeader.compact ? 9 : 11 }
                            ActionButton {
                                id: shoppingExportAction
                                objectName: "shoppingExportButton"
                                visible: backend.shoppingCanExport
                                enabled: backend.shoppingCanExport
                                text: "Выгрузить"
                                primary: true
                                implicitHeight: 42
                                font.pixelSize: shoppingHeader.compact ? 10 : 12
                                leftPadding: 12
                                rightPadding: 12
                                contentItem: RowLayout {
                                    spacing: 8
                                    Text {
                                        text: shoppingExportAction.text
                                        font: shoppingExportAction.font
                                        color: shoppingExportAction.enabled ? "white" : shoppingExportAction.disabledTextColor
                                        verticalAlignment: Text.AlignVCenter
                                    }
                                    Image {
                                        objectName: "shoppingExportIcon"
                                        Layout.preferredWidth: 18
                                        Layout.preferredHeight: 18
                                        sourceSize.width: 36
                                        sourceSize.height: 36
                                        source: "data:image/svg+xml;utf8," + encodeURIComponent(
                                            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v13m-5-5 5 5 5-5M3 15v4a3 3 0 0 0 3 3h12a3 3 0 0 0 3-3v-4"/></svg>')
                                    }
                                }
                                onClicked: backend.copyShoppingList()
                            }
                            Item { Layout.fillWidth: true; Layout.minimumWidth: 0 }
                            ActionButton {
                                id: shoppingCalculationAction
                                objectName: "shoppingCalculateButton"
                                Layout.minimumWidth: shoppingHeader.compact ? 200 : 240
                                Layout.preferredWidth: shoppingHeader.compact ? 200 : 240
                                Layout.maximumWidth: shoppingHeader.compact ? 200 : 240
                                text: !backend.menuConfirmed ? "Подтвердить меню" : backend.shoppingBusy ? "Расчёт…" : backend.shoppingReady ? "Пересчитать стоимость продуктов" : "Рассчитать стоимость продуктов"
                                primary: true
                                font.pixelSize: shoppingHeader.compact ? 10 : 12
                                implicitHeight: 42
                                leftPadding: 12; rightPadding: 12
                                enabled: backend.menuConfirmed ? backend.shoppingCanCalculate : backend.currentWeekHasMenu
                                onClicked: backend.menuConfirmed ? backend.calculateShopping() : backend.confirmMenu()
                                contentItem: Text {
                                    text: shoppingCalculationAction.text
                                    font: shoppingCalculationAction.font
                                    color: shoppingCalculationAction.enabled ? "white" : shoppingCalculationAction.disabledTextColor
                                    wrapMode: Text.WordWrap
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                }
                            }
                        }
                    }
                    Item {
                        id: shoppingStoresArea
                        visible: backend.storeTotals.length > 0
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        implicitHeight: Math.ceil(backend.storeTotals.length / 5) * 80 + Math.max(0, Math.ceil(backend.storeTotals.length / 5) - 1) * 12
                        Grid {
                            id: shoppingStoresGrid
                            objectName: "shoppingStoresGrid"
                            width: parent.width
                            columns: 5
                            spacing: 12
                            Repeater {
                                model: backend.storeTotals
                                delegate: Panel {
                                    id: storeCard
                                    required property var modelData
                                    objectName: "shoppingStoreCard"
                                    width: Math.max(0, (shoppingStoresArea.width - 4 * shoppingStoresGrid.spacing) / 5)
                                    height: 80
                                    color: storeCardMouse.containsMouse ? "#f0f5ea" : "white"
                                    ColumnLayout {
                                        anchors.fill: parent; anchors.margins: 12; spacing: 6
                                        Text { Layout.fillWidth: true; Layout.minimumWidth: 0; text: storeCard.modelData.name; color: window.ink; font.pixelSize: 14; font.weight: Font.DemiBold; elide: Text.ElideRight }
                                        Caption { Layout.fillWidth: true; Layout.minimumWidth: 0; text: storeCard.modelData.count + " продуктов · " + window.price(storeCard.modelData.selected); color: "#2c7a5e"; font.pixelSize: 11; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                                    }
                                    MouseArea {
                                        id: storeCardMouse
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: storeShoppingDialog.openFor(storeCard.modelData.name)
                                    }
                                    Accessible.role: Accessible.Button
                                    Accessible.name: modelData.name + ", " + modelData.count + " продуктов"
                                    Accessible.onPressAction: storeShoppingDialog.openFor(modelData.name)
                                }
                            }
                        }
                    }
                    Item {
                        Layout.fillWidth: true
                        implicitHeight: 24
                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 12
                            anchors.rightMargin: 42
                            spacing: 10
                            Item { Layout.minimumWidth: 24; Layout.preferredWidth: 24; Layout.maximumWidth: 24 }
                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 14
                                Caption { text: "Продукт и количество"; Layout.fillWidth: true }
                                Caption { text: "Магазин"; Layout.minimumWidth: 142; Layout.preferredWidth: 142; Layout.maximumWidth: 142 }
                                Caption { text: "Скидка"; horizontalAlignment: Text.AlignHCenter; Layout.minimumWidth: 76; Layout.preferredWidth: 76; Layout.maximumWidth: 76 }
                                Caption { text: "Стоимость"; horizontalAlignment: Text.AlignRight; Layout.minimumWidth: 100; Layout.preferredWidth: 100; Layout.maximumWidth: 100 }
                            }
                        }
                    }
                    ScrollView {
                        id: shoppingScroll
                        Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                        rightPadding: 18
                        contentWidth: availableWidth
                        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                        ScrollBar.vertical: ScrollBar {
                            parent: shoppingScroll
                            x: shoppingScroll.width - width
                            width: 6
                            height: shoppingScroll.availableHeight
                            policy: ScrollBar.AsNeeded
                        }
                        ColumnLayout {
                            width: shoppingScroll.availableWidth; spacing: 7
                            Repeater {
                                model: backend.shopping
                                delegate: ShoppingRow {
                                    required property var modelData
                                    Layout.fillWidth: true
                                    product: modelData
                                    highlightMissingPrice: backend.shoppingReady && !backend.shoppingBusy
                                    onCheckedRequested: function(checked) { backend.checkProduct(modelData.id, checked) }
                                    onProductMappingRequested: productMappingDialog.openFor(modelData)
                                }
                            }
                        }
                    }
                    Panel {
                        id: shoppingTotals
                        objectName: "shoppingTotalsFooter"
                        readonly property int pricedCount: backend.shopping.length - backend.unpricedCount
                        readonly property real pricedRatio: backend.shopping.length > 0 ? pricedCount / backend.shopping.length : 0
                        Layout.fillWidth: true
                        Layout.rightMargin: shoppingScroll.rightPadding
                        implicitHeight: 88
                        radius: 18
                        color: "#eaf1e6"
                        border.color: "#d9e5d3"

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 24
                            anchors.rightMargin: 24
                            anchors.topMargin: 10
                            anchors.bottomMargin: 10
                            spacing: 24

                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                spacing: 8
                                RowLayout {
                                    spacing: 10
                                    Caption {
                                        text: "Цены найдены"
                                        color: "#60745e"
                                        font.pixelSize: 13
                                    }
                                    Text {
                                        objectName: "shoppingPricedCount"
                                        text: shoppingTotals.pricedCount + " из " + backend.shopping.length
                                        color: window.ink
                                        font.pixelSize: 17
                                        font.weight: Font.DemiBold
                                    }
                                }
                                Rectangle {
                                    Layout.preferredWidth: 220
                                    Layout.maximumWidth: parent.width
                                    implicitHeight: 5
                                    radius: 2.5
                                    color: "#d6e2d0"
                                    Rectangle {
                                        width: parent.width * shoppingTotals.pricedRatio
                                        height: parent.height
                                        radius: parent.radius
                                        color: "#729568"
                                    }
                                }
                            }

                            ColumnLayout {
                                Layout.alignment: Qt.AlignVCenter | Qt.AlignRight
                                spacing: 3
                                Caption {
                                    Layout.alignment: Qt.AlignRight
                                    text: backend.shoppingCanExport ? "Итоговая сумма" : "Текущая сумма"
                                    color: "#60745e"
                                    font.pixelSize: 12
                                }
                                Text {
                                    objectName: "shoppingCurrentTotal"
                                    Layout.alignment: Qt.AlignRight
                                    text: backend.shoppingReady || shoppingTotals.pricedCount > 0 ? window.price(backend.total) : "— ₾"
                                    color: "#275d47"
                                    font.pixelSize: 30
                                    font.weight: Font.DemiBold
                                }
                            }
                        }
                    }
                }

                // PREFERENCES
                PreferencesPage { backend: window.backend }
            }
        }
    }

    WeekPicker {
        id: weekPicker
        backend: window.backend
        onWeekSelected: function(startDate) {
            mealSchedule.prepare(startDate)
            weekPicker.close()
            mealSchedule.open()
        }
    }

    MealScheduleDialog {
        id: mealSchedule
        backend: window.backend
        onMenuReady: {
            window.page = 1
            window.showToast("Меню подобрано. Проверьте блюда и подтвердите меню.", 5000)
        }
        onChangeWeekRequested: weekPicker.open()
    }

    AddRecipeDialog {
        id: addRecipeDialog
        backend: window.backend
    }
    Connections {
        target: addRecipeDialog
        function onClosed() {
            if (window.deferredManualMeal >= 0) {
                var slot = window.deferredManualMeal
                window.deferredManualMeal = -1
                Qt.callLater(function() { if (backend.manualMealPending) addRecipeDialog.createForMeal(slot) })
            }
        }
    }

    RecipeDialog {
        id: recipeDialog
        backend: window.backend
        dish: window.selectedRecipe
    }
    ProductMappingDialog {
        id: productMappingDialog
        objectName: "productMappingDialog"
        backend: window.backend
    }
    StoreShoppingDialog {
        id: storeShoppingDialog
        objectName: "storeShoppingDialog"
        backend: window.backend
        onProductMappingRequested: function(product) { productMappingDialog.openFor(product) }
    }
    Popup {
        id: toast
        x: (window.width - width) / 2
        y: window.height - height - 30
        width: Math.min(650, window.width - 60)
        padding: 18
        property string message: ""
        property real remainingMs: 5000
        property real deadline: 0
        property bool countdownActive: false

        function pauseCountdown() {
            if (toastTimer.running) {
                remainingMs = Math.max(1, deadline - Date.now())
                toastTimer.stop()
            }
        }
        function resumeCountdown() {
            if (!countdownActive || toastHover.hovered) return
            toastTimer.interval = Math.max(1, remainingMs)
            deadline = Date.now() + toastTimer.interval
            toastTimer.restart()
        }

        enter: Transition {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 180; easing.type: Easing.OutCubic }
        }
        exit: Transition {
            NumberAnimation { property: "opacity"; to: 0; duration: 180; easing.type: Easing.InCubic }
        }
        background: Rectangle {
            color: "#254f3e"
            radius: 12
            HoverHandler {
                id: toastHover
                onHoveredChanged: {
                    if (hovered) toast.pauseCountdown()
                    else toast.resumeCountdown()
                }
            }
        }
        onAboutToHide: {
            countdownActive = false
            toastTimer.stop()
        }
        contentItem: RowLayout {
            spacing: 16
            Text {
                Layout.fillWidth: true
                text: toast.message
                color: "white"
                wrapMode: Text.WordWrap
                font.pixelSize: 14
            }
            Button {
                implicitWidth: 28
                implicitHeight: 28
                Accessible.name: "Закрыть уведомление"
                onClicked: toast.close()
                background: Rectangle { radius: 6; color: parent.hovered ? "#3c6753" : "transparent" }
                contentItem: Text { text: "×"; color: "white"; font.pixelSize: 22; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
            }
        }
        Timer { id: toastTimer; interval: 5000; onTriggered: toast.close() }
    }
    Connections {
        target: backend
        function onMessage(text) { window.showToast(text, 5000) }
        function onManualMealRecipeRequested(slot) {
            if (addRecipeDialog.visible) window.deferredManualMeal = slot
            else addRecipeDialog.createForMeal(slot)
        }
    }
}
