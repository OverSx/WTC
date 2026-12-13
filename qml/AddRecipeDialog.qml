import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: dialog
    required property QtObject backend
    property string errorMessage: ""
    property string importNotice: ""
    property string sourceUrl: ""
    property string editingRecipeId: ""
    property bool forMealSlot: false
    property int requestedMealSlot: 0
    function createForMeal(slot) {
        editingRecipeId = ""
        forMealSlot = true
        requestedMealSlot = slot
        open()
    }
    function createRecipe() {
        forMealSlot = false
        editingRecipeId = ""
        open()
    }
    function editRecipe(recipeId) {
        forMealSlot = false
        editingRecipeId = recipeId
        open()
    }
    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(740, parent.width - 64)
    height: Math.min(700, parent.height - 64)
    padding: 24
    modal: true
    closePolicy: Popup.CloseOnEscape
    title: editingRecipeId ? "Редактировать рецепт" : forMealSlot ? "Добавить рецепт для меню" : "Добавить рецепт"
    ListModel { id: ingredientRows }
    ListModel { id: stepRows }
    property var revealRepeater: null
    property var revealButton: null

    function revealNewRow(repeater, button) {
        revealRepeater = repeater
        revealButton = button
        revealTimer.restart()
    }
    function scrollToNewRow() {
        if (!visible || !revealRepeater || !revealButton) return
        var row = revealRepeater.itemAt(revealRepeater.count - 1)
        var flickable = form.contentItem
        if (!row || !flickable) return
        var top = row.mapToItem(formColumn, 0, 0).y
        var bottom = revealButton.mapToItem(formColumn, 0, revealButton.height).y + 12
        var target = flickable.contentY
        if (bottom > target + flickable.height) target = bottom - flickable.height
        if (top < target) target = top - 8
        target = Math.max(0, Math.min(target, Math.max(0, flickable.contentHeight - flickable.height)))
        flickable.cancelFlick()
        scrollAnimation.stop()
        scrollAnimation.to = target
        scrollAnimation.start()
    }
    Timer { id: revealTimer; interval: 32; onTriggered: dialog.scrollToNewRow() }
    NumberAnimation {
        id: scrollAnimation
        target: form.contentItem
        property: "contentY"
        duration: 180
        easing.type: Easing.OutCubic
    }
    onOpened: form.contentItem.contentY = 0
    onClosed: { revealTimer.stop(); scrollAnimation.stop(); dialog.backend.recipeImporter.cancel(); importDialog.close(); if (forMealSlot) backend.cancelManualMeal(); forMealSlot = false }

    function applyImportedRecipe(data) {
        menuDays.currentIndex = 0
        recipeName.text = data.title
        meal.currentIndex = [0, 3, 1, 2].indexOf(data.meal)
        minutes.setValue(data.minutes)
        calories.setValue(data.kcal)
        ingredientRows.clear()
        for (var i = 0; i < data.ingredients.length; ++i) ingredientRows.append(data.ingredients[i])
        stepRows.clear()
        for (var j = 0; j < data.steps.length; ++j) stepRows.append({ body: data.steps[j] })
        sourceUrl = data.sourceUrl
        importNotice = data.notice
        errorMessage = ""
        scrollAnimation.stop()
        form.contentItem.contentY = 0
    }
    Connections {
        target: dialog.backend.recipeImporter
        function onLoaded(data) {
            if (!dialog.visible || !importDialog.visible) return
            dialog.applyImportedRecipe(data)
            importDialog.close()
        }
        function onFailed(message) { importError.text = message }
    }

    component Field: TextField {
        id: input
        implicitHeight: 42
        color: "#294332"
        placeholderTextColor: "#99a396"
        selectByMouse: true
        leftPadding: 12
        rightPadding: 12
        font.pixelSize: 14
        selectionColor: "#dfead6"
        selectedTextColor: "#294332"
        background: Rectangle {
            radius: 9
            color: "white"
            border.color: input.activeFocus ? "#8fb07e" : "#dce5d6"
        }
    }
    component FieldLabel: Text {
        color: "#35513b"
        font.pixelSize: 13
        font.weight: Font.DemiBold
    }

    component UnitSelector: ComboBox {
        id: unitControl
        implicitHeight: 42
        model: ["Граммы", "Штуки"]
        leftPadding: 10
        rightPadding: 28
        contentItem: Text { text: unitControl.displayText; color: "#294332"; font.pixelSize: 13; verticalAlignment: Text.AlignVCenter }
        indicator: Image {
            width: 14; height: 14
            x: unitControl.width - width - 9
            y: (unitControl.height - height) / 2
            sourceSize.width: 14; sourceSize.height: 14
            source: "data:image/svg+xml;utf8," + encodeURIComponent("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16' fill='none'><path d='M4 6L8 10L12 6' stroke='#6e8965' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round'/></svg>")
        }
        background: Rectangle { radius: 9; color: "white"; border.color: unitControl.activeFocus ? "#8fb07e" : "#dce5d6" }
        delegate: ItemDelegate {
            id: unitOption
            required property int index
            required property string modelData
            width: unitControl.width - 12
            implicitHeight: 38
            highlighted: unitControl.highlightedIndex === index
            contentItem: Text { text: unitOption.modelData; color: "#294332"; font.pixelSize: 13; verticalAlignment: Text.AlignVCenter }
            background: Rectangle { radius: 7; color: unitOption.highlighted || unitOption.hovered ? "#eaf1e2" : "white" }
            onClicked: { unitControl.currentIndex = index; unitControl.activated(index); unitControl.popup.close() }
        }
        popup: Popup {
            y: unitControl.height + 5
            width: unitControl.width
            padding: 6
            implicitHeight: contentItem.implicitHeight + 12
            background: Rectangle { color: "white"; radius: 10; border.color: "#dce5d6" }
            contentItem: ListView {
                clip: true
                implicitHeight: contentHeight
                model: unitControl.popup.visible ? unitControl.delegateModel : null
                currentIndex: unitControl.highlightedIndex
                spacing: 2
            }
        }
    }

    onAboutToShow: {
        recipeName.text = ""
        meal.currentIndex = forMealSlot ? requestedMealSlot : 0
        minutes.setValue(30)
        calories.setValue(400)
        menuDays.currentIndex = 0
        ingredientRows.clear()
        ingredientRows.append({ ingredientName: "", grams: "", unit: "g" })
        stepRows.clear()
        stepRows.append({ body: "" })
        errorMessage = ""
        importNotice = ""
        sourceUrl = ""
        if (editingRecipeId) {
            var data = backend.recipeForEditing(editingRecipeId)
            recipeName.text = data.title
            meal.currentIndex = [0, 3, 1, 2].indexOf(data.meal)
            minutes.setValue(data.minutes)
            calories.setValue(data.kcal)
            menuDays.currentIndex = (data.menuDays || 1) - 1
            ingredientRows.clear()
            for (var i = 0; i < data.ingredientItems.length; ++i) {
                var ingredient = data.ingredientItems[i]
                ingredientRows.append({ ingredientName: ingredient.name, grams: String(ingredient.amount), unit: ingredient.unit })
            }
            if (!ingredientRows.count) ingredientRows.append({ ingredientName: "", grams: "", unit: "g" })
            stepRows.clear()
            var lines = data.steps.split(/\n+/)
            for (var j = 0; j < lines.length; ++j) {
                var body = lines[j].replace(/^\s*\d+[.)]\s*/, "").trim()
                if (body) stepRows.append({ body: body })
            }
            if (!stepRows.count) stepRows.append({ body: "" })
            sourceUrl = data.sourceUrl || ""
        }
    }
    background: Rectangle { radius: 22; color: "#f8faf5"; border.color: "#dce5de" }
    header: Item {
        implicitHeight: 76
        ColumnLayout {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 24
            anchors.rightMargin: 72
            spacing: 7
            Text { text: dialog.title; color: "#233c31"; font.pixelSize: 26; font.weight: Font.DemiBold }
        }
        ActionButton {
            anchors.top: parent.top
            anchors.right: parent.right
            anchors.topMargin: 14
            anchors.rightMargin: 16
            text: "×"
            quiet: true
            implicitWidth: 32
            implicitHeight: 32
            leftPadding: 0
            rightPadding: 0
            font.pixelSize: 24
            padding: 0
            contentItem: Item {
                Image {
                    anchors.centerIn: parent
                    width: 18
                    height: 18
                    sourceSize.width: 18
                    sourceSize.height: 18
                    source: "data:image/svg+xml;utf8," + encodeURIComponent("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 18 18' fill='none'><path d='M4 4L14 14M14 4L4 14' stroke='#255a49' stroke-width='1.8' stroke-linecap='round'/></svg>")
                }
            }
            onClicked: dialog.close()
            Accessible.name: "Закрыть добавление рецепта"
        }
    }
    contentItem: ScrollView {
        id: form
        clip: true
        rightPadding: 18
        contentWidth: availableWidth
        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
        ScrollBar.vertical: ScrollBar {
            parent: form
            x: form.width - width
            width: 6
            height: form.availableHeight
            policy: ScrollBar.AsNeeded
        }
        ColumnLayout {
            id: formColumn
            width: form.availableWidth
            spacing: 12
            Text {
                visible: dialog.importNotice !== ""
                Layout.fillWidth: true
                text: dialog.importNotice
                color: "#857044"
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }
            FieldLabel { text: "Название блюда *" }
            Field { id: recipeName; Layout.fillWidth: true; placeholderText: "Например, курица с овощами" }
            RowLayout {
                Layout.fillWidth: true
                spacing: 18
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 1
                    spacing: 8
                    FieldLabel { text: "Приём пищи" }
                    ComboBox {
                        id: meal
                        Layout.fillWidth: true
                        implicitHeight: 42
                        model: ["Завтрак", "Бранч", "Обед", "Ужин"]
                        leftPadding: 12
                        rightPadding: 32
                        contentItem: Text { text: meal.displayText; color: "#294332"; font.pixelSize: 14; verticalAlignment: Text.AlignVCenter }
                        indicator: Image {
                            width: 16
                            height: 16
                            x: meal.width - width - 12
                            y: (meal.height - height) / 2
                            sourceSize.width: 16
                            sourceSize.height: 16
                            source: "data:image/svg+xml;utf8," + encodeURIComponent("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16' fill='none'><path d='M4 6L8 10L12 6' stroke='#6e8965' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round'/></svg>")
                        }
                        background: Rectangle { radius: 9; color: "white"; border.color: meal.activeFocus ? "#8fb07e" : "#dce5d6" }
                        delegate: ItemDelegate {
                            id: option
                            required property int index
                            required property string modelData
                            width: meal.width - 12
                            implicitHeight: 38
                            highlighted: meal.highlightedIndex === index
                            contentItem: Text { text: option.modelData; color: "#294332"; font.pixelSize: 14; verticalAlignment: Text.AlignVCenter }
                            background: Rectangle { radius: 7; color: option.highlighted || option.hovered ? "#eaf1e2" : "white" }
                            onClicked: { meal.currentIndex = index; meal.popup.close() }
                        }
                        popup: Popup {
                            y: meal.height + 5
                            width: meal.width
                            padding: 6
                            implicitHeight: contentItem.implicitHeight + 12
                            background: Rectangle { color: "white"; radius: 10; border.color: "#dce5d6" }
                            contentItem: ListView {
                                clip: true
                                implicitHeight: contentHeight
                                model: meal.popup.visible ? meal.delegateModel : null
                                currentIndex: meal.highlightedIndex
                                spacing: 2
                            }
                        }
                    }
                }
                ColumnLayout {
                    spacing: 8
                    FieldLabel { text: "Время, мин" }
                    NumberField {
                        id: minutes
                        minimum: 0
                        value: 30
                    }
                }
                ColumnLayout {
                    spacing: 8
                    FieldLabel { text: "Ккал на порцию" }
                    NumberField {
                        id: calories
                        minimum: 0
                        maximum: 10000
                        value: 400
                        stepSize: 10
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 14
                FieldLabel { text: "На сколько дней" }
                ChoiceBox { id: menuDays; model: ["На 1 день", "На 2 дня"]; Layout.preferredWidth: 150 }
                Text {
                    Layout.fillWidth: true
                    text: "Ингредиенты — на 1 порцию. На 2 дня: количество × люди × 2. Остаток идёт в завтрашний обед или ужин; в пятницу новую готовку на 2 дня не ставим."
                    color: "#7b867d"; font.pixelSize: 11; wrapMode: Text.WordWrap
                }
            }
            Rectangle { Layout.fillWidth: true; height: 1; color: "#e3eadd"; Layout.topMargin: 6; Layout.bottomMargin: 4 }
            FieldLabel { text: "Ингредиенты на 1 порцию *" }
            Repeater {
                id: ingredientsRepeater
                model: ingredientRows
                delegate: RowLayout {
                    id: ingredientRow
                    required property int index
                    required property string ingredientName
                    required property string grams
                    required property string unit
                    Layout.fillWidth: true
                    spacing: 10
                    Field {
                        Layout.fillWidth: true
                        placeholderText: "Ингредиент"
                        text: ingredientRow.ingredientName
                        onTextEdited: ingredientRows.setProperty(ingredientRow.index, "ingredientName", text)
                    }
                    Field {
                        Layout.preferredWidth: 95
                        placeholderText: "Кол-во"
                        text: ingredientRow.grams
                        inputMethodHints: Qt.ImhDigitsOnly
                        maximumLength: 7
                        validator: RegularExpressionValidator { regularExpression: /[0-9]{0,7}/ }
                        onTextEdited: ingredientRows.setProperty(ingredientRow.index, "grams", text)
                    }
                    UnitSelector {
                        Layout.preferredWidth: 114
                        currentIndex: ingredientRow.unit === "pcs" ? 1 : 0
                        onActivated: function(index) { ingredientRows.setProperty(ingredientRow.index, "unit", index === 0 ? "g" : "pcs") }
                    }
                    ActionButton {
                        text: "×"; quiet: true; implicitWidth: 28; leftPadding: 0; rightPadding: 0; font.pixelSize: 19
                        Accessible.name: "Удалить ингредиент"
                        onClicked: {
                            if (ingredientRows.count > 1) ingredientRows.remove(ingredientRow.index)
                            else { ingredientRows.setProperty(0, "ingredientName", ""); ingredientRows.setProperty(0, "grams", ""); ingredientRows.setProperty(0, "unit", "g") }
                        }
                    }
                }
            }
            ActionButton {
                id: addIngredientButton
                text: "+ Добавить ингредиент"
                quiet: true
                font.pixelSize: 12
                onClicked: {
                    ingredientRows.append({ ingredientName: "", grams: "", unit: "g" })
                    dialog.revealNewRow(ingredientsRepeater, addIngredientButton)
                }
            }
            FieldLabel { text: "Как приготовить" }
            Repeater {
                id: stepsRepeater
                model: stepRows
                delegate: RowLayout {
                    id: stepRow
                    required property int index
                    required property string body
                    Layout.fillWidth: true
                    spacing: 10
                    Text {
                        text: (stepRow.index + 1) + "."
                        Layout.preferredWidth: 24
                        Layout.alignment: Qt.AlignTop
                        Layout.topMargin: 13
                        color: "#6c8961"
                        font.pixelSize: 14
                        font.weight: Font.DemiBold
                    }
                    TextArea {
                        id: stepInput
                        Layout.fillWidth: true
                        implicitHeight: Math.max(60, contentHeight + 24)
                        text: stepRow.body
                        placeholderText: "Опишите шаг приготовления"
                        color: "#294332"
                        placeholderTextColor: "#99a396"
                        font.pixelSize: 14
                        padding: 12
                        selectByMouse: true
                        wrapMode: TextEdit.Wrap
                        selectionColor: "#dfead6"
                        selectedTextColor: "#294332"
                        background: Rectangle { radius: 9; color: "white"; border.color: stepInput.activeFocus ? "#8fb07e" : "#dce5d6" }
                        onTextChanged: {
                            if (stepRow.index >= 0 && stepRow.index < stepRows.count && stepRows.get(stepRow.index).body !== text)
                                stepRows.setProperty(stepRow.index, "body", text)
                        }
                    }
                    ActionButton {
                        text: "×"; quiet: true; implicitWidth: 28; leftPadding: 0; rightPadding: 0; font.pixelSize: 19
                        Layout.alignment: Qt.AlignTop
                        Accessible.name: "Удалить шаг " + (stepRow.index + 1)
                        onClicked: {
                            if (stepRows.count > 1) stepRows.remove(stepRow.index)
                            else stepRows.setProperty(0, "body", "")
                        }
                    }
                }
            }
            ActionButton {
                id: addStepButton
                text: "+ Добавить шаг"
                quiet: true
                font.pixelSize: 12
                onClicked: {
                    stepRows.append({ body: "" })
                    dialog.revealNewRow(stepsRepeater, addStepButton)
                }
            }
        }
    }
    footer: Item {
        implicitHeight: footerColumn.implicitHeight + 32
        ColumnLayout {
            id: footerColumn
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 16
            spacing: 8
            Text {
                visible: dialog.errorMessage !== ""
                Layout.fillWidth: true
                text: dialog.errorMessage
                color: "#bd5144"
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }
            RowLayout {
            Layout.fillWidth: true
            spacing: 12
            ActionButton { text: "Импортировать рецепт"; onClicked: importDialog.open() }
            Item { Layout.fillWidth: true }
            ActionButton { text: "Отмена"; onClicked: dialog.close() }
            ActionButton {
                text: dialog.editingRecipeId ? "Сохранить изменения" : "Добавить рецепт"
                primary: true
                onClicked: {
                    var ingredients = []
                    for (var i = 0; i < ingredientRows.count; ++i) {
                        var row = ingredientRows.get(i)
                        var name = row.ingredientName.trim()
                        var amount = row.grams.trim()
                        if (!name || !amount) continue
                        var quantity = Number(amount)
                        if (!/^[0-9]+$/.test(amount) || !isFinite(quantity) || quantity <= 0 || quantity > 1000000) {
                            dialog.errorMessage = "Укажите целое количество от 1 до 1000000 для ингредиента «" + name + "»."
                            return
                        }
                        ingredients.push({ name: name, amount: quantity, unit: row.unit })
                    }
                    var steps = []
                    for (var j = 0; j < stepRows.count; ++j) {
                        var body = stepRows.get(j).body.trim()
                        if (body) steps.push((steps.length + 1) + ". " + body)
                    }
                    if (!recipeName.text.trim()) {
                        dialog.errorMessage = "Укажите название блюда."
                        recipeName.forceActiveFocus()
                        return
                    }
                    if (!ingredients.length) {
                        dialog.errorMessage = "Добавьте хотя бы один ингредиент с названием и количеством."
                        return
                    }
                    minutes.commit()
                    calories.commit()
                    var categories = [0, 3, 1, 2]
                    var saved = dialog.editingRecipeId
                        ? dialog.backend.editRecipe(dialog.editingRecipeId, recipeName.text, categories[meal.currentIndex], minutes.value, calories.value, JSON.stringify(ingredients), steps.join("\n"), dialog.sourceUrl, menuDays.currentIndex + 1)
                        : dialog.backend.addRecipe(recipeName.text, categories[meal.currentIndex], minutes.value, calories.value, JSON.stringify(ingredients), steps.join("\n"), dialog.sourceUrl, menuDays.currentIndex + 1, dialog.forMealSlot)
                    if (saved) {
                        dialog.close()
                    } else {
                        dialog.errorMessage = "Не удалось сохранить рецепт. Проверьте заполненные поля."
                    }
                }
            }
            }
        }
    }

    Dialog {
        id: importDialog
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(570, parent.width - 64)
        padding: 20
        modal: true
        closePolicy: Popup.CloseOnEscape
        title: "Импортировать с Food.ru"
        onAboutToShow: { importError.text = ""; recipeUrl.text = "" }
        onClosed: dialog.backend.recipeImporter.cancel()
        background: Rectangle { radius: 20; color: "#f8faf5"; border.color: "#dce5de" }
        header: Label {
            text: importDialog.title
            padding: 20
            color: "#233c31"
            font.pixelSize: 21
            font.weight: Font.DemiBold
        }
        contentItem: ColumnLayout {
            spacing: 14
            FieldLabel { text: "Ссылка на рецепт" }
            Field {
                id: recipeUrl
                Layout.fillWidth: true
                placeholderText: "https://food.ru/recipes/…"
                enabled: !dialog.backend.recipeImporter.busy
                onAccepted: {
                    if (text.trim() && !dialog.backend.recipeImporter.busy) dialog.backend.recipeImporter.load(text)
                }
            }
            Text {
                Layout.fillWidth: true
                text: "Данные появятся в форме для редактирования. Рецепт сохранится только после нажатия «Добавить рецепт»."
                font.pixelSize: 12
                color: "#7b867d"
                wrapMode: Text.WordWrap
            }
            Text {
                id: importError
                Layout.fillWidth: true
                visible: text !== ""
                color: "#bd5144"
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }
        }
        footer: DialogButtonBox {
            padding: 16
            background: Rectangle { color: "transparent" }
            ActionButton { text: "Отмена"; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole; onClicked: importDialog.close() }
            ActionButton {
                text: dialog.backend.recipeImporter.busy ? "Импортируется…" : "Заполнить форму"
                primary: true
                enabled: recipeUrl.text.trim() !== "" && !dialog.backend.recipeImporter.busy
                DialogButtonBox.buttonRole: DialogButtonBox.ActionRole
                onClicked: { importError.text = ""; dialog.backend.recipeImporter.load(recipeUrl.text) }
            }
        }
    }
}
