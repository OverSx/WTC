import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: dialog
    required property QtObject backend
    property string storeName: ""
    property string selectedWeek: ""
    readonly property var products: backend.shopping.filter(function(product) {
        return product.store === dialog.storeName && product.priceKnown
    }).sort(function(a, b) {
        return Number(a.checked) - Number(b.checked) || b.price - a.price || a.name.localeCompare(b.name)
    })
    signal productMappingRequested(var product)
    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(1080, parent.width - 64)
    height: Math.min(720, parent.height - 64)
    padding: 24
    modal: true
    closePolicy: Popup.CloseOnEscape

    function openFor(store) {
        storeName = store
        selectedWeek = backend.currentWeekStart
        open()
    }
    background: Rectangle { radius: 22; color: "#f8faf5"; border.color: "#dce5de" }
    header: Item {
        implicitHeight: 102
        Column {
            anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
            anchors.margins: 24; anchors.rightMargin: 72
            spacing: 8
            Text { text: dialog.storeName; color: "#233c31"; font.pixelSize: 26; font.weight: Font.DemiBold }
            Text { text: dialog.backend.weekLabel + " · " + dialog.products.length + " продуктов · " + Number(dialog.products.reduce(function(sum, p) { return sum + p.price }, 0)).toFixed(2) + " ₾"; color: "#7b867d"; font.pixelSize: 12 }
        }
        ActionButton { anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 16; text: "×"; quiet: true; implicitWidth: 32; leftPadding: 0; rightPadding: 0; onClicked: dialog.close() }
    }
    contentItem: ScrollView {
        id: storeScroll
        clip: true
        rightPadding: 18
        contentWidth: availableWidth
        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
        ColumnLayout {
            width: storeScroll.availableWidth
            spacing: 8
            Repeater {
                model: dialog.products
                delegate: ShoppingRow {
                    objectName: "storeProductRow"
                    required property var modelData
                    Layout.fillWidth: true
                    product: modelData
                    onCheckedRequested: function(checked) { dialog.backend.checkProduct(modelData.id, checked) }
                    onProductMappingRequested: dialog.productMappingRequested(modelData)
                }
            }
        }
    }
    footer: Item {
        implicitHeight: 68
        ActionButton { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; anchors.rightMargin: 24; text: "Закрыть"; primary: true; onClicked: dialog.close() }
    }
    Connections {
        target: dialog.backend
        function onChanged() {
            if (dialog.visible && dialog.selectedWeek !== dialog.backend.currentWeekStart) dialog.close()
        }
    }
}
