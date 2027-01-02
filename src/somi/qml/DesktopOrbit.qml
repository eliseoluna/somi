import QtQuick

Item {
    id: art
    required property string accent
    required property bool running
    property real phase: 0
    readonly property real tilt: -16 + 10 * Math.sin(phase)
    readonly property real tiltRadians: tilt * Math.PI / 180
    readonly property real scaleFactor: Math.min(width / 340, height / 158)
    readonly property real ringDepth: 39 + 8 * Math.cos(phase)

    function orbitPoint(angle) {
        const x = 119 * Math.cos(angle)
        const y = ringDepth * Math.sin(angle)
        return Qt.point(width / 2 + (x * Math.cos(tiltRadians) - y * Math.sin(tiltRadians)) * scaleFactor,
                        height / 2 + (x * Math.sin(tiltRadians) + y * Math.cos(tiltRadians)) * scaleFactor)
    }

    NumberAnimation on phase {
        from: 0
        to: 2 * Math.PI
        duration: 16000
        loops: Animation.Infinite
        running: art.running
    }

    component Ring: Image {
        anchors.centerIn: parent
        width: 244 * art.scaleFactor
        height: (2 * art.ringDepth + 10) * art.scaleFactor
        sourceSize: Qt.size(488, 176)
        rotation: art.tilt
        smooth: true
    }

    Ring { source: "image://tray/ring-back" }

    Image {
        anchors.centerIn: parent
        width: 118 * art.scaleFactor
        height: width
        sourceSize: Qt.size(236, 236)
        source: "image://tray/orb/" + art.accent.slice(1)
        z: 2
    }

    Ring {
        source: "image://tray/ring-front"
        z: 3
    }

    Rectangle {
        readonly property real angle: art.phase + 1.1
        readonly property point spot: art.orbitPoint(angle)
        x: spot.x - width / 2
        y: spot.y - height / 2
        width: 11 * art.scaleFactor
        height: 3 * art.scaleFactor
        radius: height / 2
        color: art.accent
        rotation: art.tilt + Math.atan2(art.ringDepth * Math.cos(angle), -119 * Math.sin(angle)) * 180 / Math.PI
        z: Math.sin(angle) >= 0 ? 3 : 1
    }

    Repeater {
        model: [{size: 30, tint: "acb0d2fa"}, {size: 41, tint: "a5d8b9fa"},
                {size: 19, tint: "b29be8ff"}, {size: 25, tint: "accbbbff"},
                {size: 12, tint: "b2efc5ff"}]
        delegate: Image {
            required property var modelData
            required property int index
            readonly property real angle: art.phase + index * 2 * Math.PI / 5
            readonly property real depth: Math.sin(angle)
            readonly property point spot: art.orbitPoint(angle)
            width: modelData.size * (1 + .12 * depth) * art.scaleFactor
            height: width
            x: spot.x - width / 2
            y: spot.y - height / 2
            z: depth >= 0 ? 4 : 1
            opacity: .91 + .09 * depth
            sourceSize: Qt.size(90, 90)
            source: "image://tray/bubble/" + modelData.tint
        }
    }
}
