import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Panel {
    id: row
    required property var product
    property bool highlightMissingPrice: false
    readonly property bool missingPrice: highlightMissingPrice && product.priceKnown === false
    readonly property bool cheaperOnYarmarka: product.priceKnown === true
        && product.priceProvider === "Yarmarka" && !!product.priceSourceUrl
        && !!product.tergiOffer && (!product.tergiOffer.priceKnown || Number(product.price) < Number(product.tergiOffer.price))
    signal checkedRequested(bool checked)
    signal productMappingRequested()
    implicitHeight: informationColumn.implicitHeight + 24
    radius: 10
    color: cheaperOnYarmarka ? "#fff3c9" : product.checked ? "#f0f3ed" : missingPrice ? "#fff9ee" : "white"
    border.color: cheaperOnYarmarka ? "#dfc56c" : missingPrice ? "#d8b180" : "#e3e8e0"

    RowLayout {
        id: contentLayout
        anchors.fill: parent
        anchors.margins: 12
        anchors.rightMargin: 24
        spacing: 10
        CheckBox {
            id: bought
            Layout.minimumWidth: 24
            Layout.preferredWidth: 24
            Layout.maximumWidth: 24
            implicitHeight: 28
            padding: 0
            checked: row.product.checked
            onClicked: row.checkedRequested(checked)
            Accessible.name: row.product.name + " куплено"
            contentItem: Item {}
            indicator: Rectangle {
                x: 4
                y: (bought.height - height) / 2
                width: 16
                height: 16
                radius: 4
                color: "white"
                border.color: bought.checked ? "#669978" : "#b3c3b4"
                Image {
                    anchors.centerIn: parent
                    width: 11
                    height: 11
                    visible: bought.checked
                    sourceSize.width: 11
                    sourceSize.height: 11
                    source: "data:image/svg+xml;utf8," + encodeURIComponent("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 12 12' fill='none'><path d='M2 6L4.5 8.5L10 3' stroke='#347a53' stroke-width='1.7' stroke-linecap='round' stroke-linejoin='round'/></svg>")
                }
            }
            background: Rectangle { radius: 5; color: bought.hovered ? "#e8eee2" : "transparent" }
        }
        RowLayout {
            id: information
            Layout.fillWidth: true
            spacing: 14
            opacity: row.product.checked ? 0.5 : 1
            ColumnLayout {
                id: informationColumn
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                spacing: 5
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Text {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                        text: row.product.name
                        color: "#263f34"
                        font.pixelSize: 14
                        elide: Text.ElideRight
                    }
                    Text {
                        objectName: "userVerifiedBadge"
                        visible: row.product.userVerified === true
                        text: "✓ Проверено"
                        color: "#2c7a5e"
                        font.pixelSize: 10
                    }
                    Rectangle {
                        visible: row.missingPrice
                        Layout.preferredWidth: 20
                        Layout.preferredHeight: 20
                        radius: 10
                        color: "#f4ddbe"
                        Accessible.role: Accessible.StaticText
                        Accessible.name: "Цена не найдена"
                        Text {
                            anchors.centerIn: parent
                            text: "!"
                            color: "#986133"
                            font.pixelSize: 14
                            font.weight: Font.Bold
                        }
                    }
                }
                Text {
                    Layout.fillWidth: true
                    visible: !row.product.priceKnown && !!row.product.status
                    text: row.product.status || ""
                    color: "#7b867d"
                    font.pixelSize: 10
                    elide: Text.ElideRight
                }
                Text {
                    visible: row.product.priceProvider !== "Fixed"
                    text: row.product.priceKnown && !row.product.tergiSearchFailed ? "Заменить товар" : "Указать товар"
                    color: "#2c7a5e"
                    font.pixelSize: 11
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: row.productMappingRequested() }
                }
                Text {
                    objectName: "yarmarkaFallbackNotice"
                    Layout.fillWidth: true
                    visible: row.product.priceProvider === "Yarmarka" && row.product.tergiSearchFailed === true
                    text: "Tergi: цена не найдена. Цена с Yarmarka — укажите ссылку на товар в Tergi."
                    color: "#91672c"
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }
                Text {
                    objectName: "tergiComparisonLink"
                    Layout.fillWidth: true
                    visible: row.cheaperOnYarmarka && !!row.product.sourceUrl
                    text: row.product.tergiSearchFailed ? "Товар в Tergi — цена не найдена ↗"
                        : "Tergi — " + Number(row.product.tergiOffer ? row.product.tergiOffer.price : 0).toFixed(2) + " ₾ ↗"
                    color: "#2c7a5e"
                    font.pixelSize: 11
                    elide: Text.ElideRight
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: Qt.openUrlExternally(row.product.sourceUrl)
                    }
                }
                Text {
                    objectName: "yarmarkaPriceLink"
                    Layout.fillWidth: true
                    visible: row.cheaperOnYarmarka
                    text: "Yarmarka — " + Number(row.product.price).toFixed(2) + " ₾ ↗"
                    color: "#2c7a5e"
                    font.pixelSize: 11
                    elide: Text.ElideRight
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: Qt.openUrlExternally(row.product.priceSourceUrl)
                    }
                }
                Text { visible: !row.product.priceKnown && !!row.product.conversionNote; text: row.product.conversionNote || ""; color: "#7b867d"; font.pixelSize: 10; Layout.fillWidth: true; elide: Text.ElideRight }
                Text {
                    Layout.fillWidth: true
                    text: "Нужно " + row.product.quantity
                    color: "#7b867d"
                    font.pixelSize: 11
                    elide: Text.ElideRight
                }
            }
            Text {
                Layout.minimumWidth: 142
                Layout.preferredWidth: 142
                Layout.maximumWidth: 142
                text: row.product.store || "Уточнить магазин"
                color: "#7b867d"
                font.pixelSize: 12
                elide: Text.ElideRight
            }
            Text {
                Layout.minimumWidth: 76
                Layout.preferredWidth: 76
                Layout.maximumWidth: 76
                text: row.product.discount ? "−" + row.product.discount + "%" : "—"
                color: row.product.discount ? "#a66c2c" : "#a4ada4"
                font.pixelSize: 12
                horizontalAlignment: Text.AlignHCenter
            }
            Text {
                Layout.minimumWidth: 100
                Layout.preferredWidth: 100
                Layout.maximumWidth: 100
                text: row.product.priceKnown === false ? "Нет цены" : Number(row.product.price).toFixed(2) + " ₾"
                color: "#263f34"
                font.pixelSize: 14
                font.weight: Font.DemiBold
                horizontalAlignment: Text.AlignRight
            }
        }
    }
}
