import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: dialog
    required property QtObject backend
    property string ingredient: ""
    readonly property bool nosteIngredient: backend.isNosteIngredient(ingredient)
    property bool hasSavedMapping: false
    property string errorMessage: ""
    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(620, parent.width - 64)
    height: Math.min(580, parent.height - 64)
    padding: 24
    modal: true
    closePolicy: Popup.CloseOnEscape

    function openFor(product) {
        ingredient = product.name
        var saved = backend.preferredProduct(ingredient)
        hasSavedMapping = !!saved.url
        productUrl.text = saved.url || product.sourceUrl || ""
        packAmount.setValue(saved.amount || 0)
        packUnit.currentIndex = Math.max(0, ["g", "ml", "pcs"].indexOf(saved.unit || product.packUnit || "g"))
        errorMessage = ""
        open()
    }
    background: Rectangle { radius: 22; color: "#f8faf5"; border.color: "#dce5de" }
    header: Item {
        implicitHeight: 70
        Text { anchors.left: parent.left; anchors.top: parent.top; anchors.margins: 24; text: "Товар для ингредиента"; color: "#233c31"; font.pixelSize: 24; font.weight: Font.DemiBold }
        ActionButton { anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 16; text: "×"; quiet: true; implicitWidth: 32; leftPadding: 0; rightPadding: 0; onClicked: dialog.close() }
    }
    contentItem: ColumnLayout {
        spacing: 12
        Text { Layout.fillWidth: true; text: dialog.ingredient; font.pixelSize: 17; font.weight: Font.DemiBold; color: "#294332"; wrapMode: Text.WordWrap }
        Text { Layout.fillWidth: true; text: "Вставьте ссылку на конкретный товар. Приложение запомнит выбор и будет сравнивать цены именно на него в будущих неделях."; color: "#7b867d"; font.pixelSize: 12; wrapMode: Text.WordWrap }
        TextField {
            id: productUrl
            objectName: "preferredProductUrl"
            Layout.fillWidth: true
            implicitHeight: 42
            placeholderText: dialog.nosteIngredient ? "https://nostecompany.ge/en/products/…/" : "https://tergi.app/product/…"
            color: "#294332"
            selectByMouse: true
            background: Rectangle { radius: 9; color: "white"; border.color: productUrl.activeFocus ? "#8fb07e" : "#dce5d6" }
        }
        ActionButton { text: "Открыть поиск товаров ↗"; quiet: true; onClicked: Qt.openUrlExternally(dialog.nosteIngredient ? "https://nostecompany.ge/en/products/" : "https://tergi.app/catalog?section=grocery&lang=ru&q=" + encodeURIComponent(dialog.ingredient)) }
        Text { visible: !dialog.nosteIngredient; text: "Размер одной продаваемой упаковки"; color: "#294332"; font.pixelSize: 13 }
        RowLayout {
            visible: !dialog.nosteIngredient
            NumberField { id: packAmount; minimum: 0; maximum: 1000000; value: 0; Layout.fillWidth: true }
            ChoiceBox { id: packUnit; model: ["Граммы", "Миллилитры", "Штуки"]; Layout.preferredWidth: 180 }
        }
        Text { visible: !dialog.nosteIngredient; Layout.fillWidth: true; text: "0 — прочитать размер с сайта. Если там ошибка вроде «0,300 г», укажите верный вес, например 300 г. Цены вводить не нужно."; color: "#7b867d"; font.pixelSize: 11; wrapMode: Text.WordWrap }
        Text { visible: dialog.errorMessage.length > 0; Layout.fillWidth: true; text: dialog.errorMessage; color: "#96534e"; font.pixelSize: 12; wrapMode: Text.WordWrap }
        Item { Layout.fillHeight: true }
    }
    footer: Item {
        implicitHeight: 72
        RowLayout {
            anchors.fill: parent; anchors.margins: 16
            ActionButton { text: "Автоподбор"; enabled: dialog.hasSavedMapping; quiet: true; onClicked: { backend.clearPreferredProduct(dialog.ingredient); dialog.close() } }
            Item { Layout.fillWidth: true }
            ActionButton { text: "Отмена"; onClicked: dialog.close() }
            ActionButton {
                text: "Запомнить товар"
                primary: true
                onClicked: {
                    packAmount.commit()
                    if (backend.savePreferredProduct(dialog.ingredient, productUrl.text.trim(), packAmount.value, ["g", "ml", "pcs"][packUnit.currentIndex])) dialog.close()
                    else dialog.errorMessage = "Проверьте ссылку и размер упаковки."
                }
            }
        }
    }
}
