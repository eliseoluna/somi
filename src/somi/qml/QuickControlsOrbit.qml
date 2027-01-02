import QtQuick

Item {
    id: layer
    required property string accent
    required property bool running
    required property int panelSize
    required property int panelX
    required property int panelY
    readonly property alias phase: orbit.phase

    // The Quick framebuffer replaces the corresponding area of the
    // translucent Windows widget. Paint the same panel surface into it.
    Image {
        x: -layer.panelX
        y: -layer.panelY
        width: layer.panelSize
        height: layer.panelSize
        sourceSize: Qt.size(layer.panelSize * 2, layer.panelSize * 2)
        source: "image://tray/quick-panel"
    }

    DesktopOrbit {
        id: orbit
        anchors.fill: parent
        accent: layer.accent
        running: layer.running
    }
}
