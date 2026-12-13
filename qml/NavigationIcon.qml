import QtQuick

Image {
    id: icon
    required property int pageIndex
    property color strokeColor: "#68756a"
    width: 20
    height: 20
    sourceSize.width: 40
    sourceSize.height: 40
    readonly property var paths: [
        '<path d="M3 10.5 12 3l9 7.5M5 9v11h5v-6h4v6h5V9"/>',
        '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 10h18m-14 4h2m4 0h2m-8 4h2m4 0h2"/>',
        '<path d="M12 5v16m0-16C9 3 5 3 2 4v15c3-1 7-1 10 2 3-3 7-3 10-2V4c-3-1-7-1-10 1ZM5 8h4m-4 4h4m6-4h4m-4 4h4"/>',
        '<path d="m8 3-4 7m12-7 4 7M2 10h20l-2 10H4L2 10Zm6 4v3m4-3v3m4-3v3"/>',
        '<path d="M3 6h5m4 0h9M3 12h11m4 0h3M3 18h2m4 0h12"/><circle cx="10" cy="6" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="7" cy="18" r="2"/>'
    ]
    source: "data:image/svg+xml;utf8," + encodeURIComponent(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="'
        + strokeColor + '" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'
        + paths[pageIndex] + '</svg>')
}
