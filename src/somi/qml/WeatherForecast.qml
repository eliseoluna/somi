import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: report
    required property var rows
    required property var hero
    required property string location
    required property bool weekly
    required property bool home
    required property bool running

    readonly property bool night: !weekly && (hero.night ?? false)
    readonly property bool wetSky: ["rain", "storm", "fog"].includes(hero.icon)
    readonly property real minimum: rows.length ? Math.min(...rows.map(row => row.low), hero.low ?? Infinity) - 2 : 0
    readonly property real maximum: rows.length ? Math.max(...rows.map(row => row.high), hero.high ?? -Infinity) + 2 : 1
    readonly property color nightInk: "#f8fbff"
    readonly property color dayInk: "#26395b"
    spacing: 9

    function position(value) {
        return Math.min(1, Math.max(0, (value - minimum) / (maximum - minimum)))
    }

    Rectangle {
        objectName: "weatherHeroCard"
        Layout.fillWidth: true
        implicitHeight: Math.max(97, forecastTitle.implicitHeight + 16)
        radius: 23
        border.color: report.night ? "#615e90" : "#a9bfdc"
        gradient: Gradient {
            GradientStop { position: 0; color: report.night ? "#292e60" : "#e9f8ff" }
            GradientStop { position: 1; color: report.night ? "#505280" : report.wetSky ? "#cdd5ee" : "#c6dbee" }
        }
        Accessible.name: report.location + ", " + (report.hero.description || "")

        ColumnLayout {
            id: forecastTitle
            anchors.left: parent.left
            anchors.right: illustration.left
            anchors.verticalCenter: parent.verticalCenter
            anchors.leftMargin: 15
            anchors.rightMargin: 4
            spacing: 2

            Label {
                Layout.fillWidth: true
                text: (report.home ? "Home · " : "") + report.location
                color: report.night ? "#dbe6ff" : "#3f597d"
                font.pixelSize: 12
                font.weight: Font.DemiBold
                textFormat: Text.PlainText
                elide: Text.ElideRight
            }
            Label {
                color: report.night ? report.nightInk : report.dayInk
                font.pixelSize: 27
                font.weight: Font.Bold
                text: !report.hero.unit ? "" : report.weekly ? report.hero.low + "–" + report.hero.high + report.hero.unit
                                                            : report.hero.temperature + report.hero.unit
            }
            Label {
                Layout.fillWidth: true
                text: report.hero.description || ""
                color: report.night ? report.nightInk : report.dayInk
                font.weight: Font.DemiBold
                textFormat: Text.PlainText
                wrapMode: Text.WordWrap
            }
            Label {
                Layout.fillWidth: true
                color: report.night ? "#dbe6ff" : "#3f597d"
                font.pixelSize: 12
                wrapMode: Text.WordWrap
                text: !report.hero.unit ? "" : report.weekly ? "Seven-day temperature range"
                     : "Feels " + report.hero.feels + report.hero.unit
                       + " · H " + report.hero.high + "° · L " + report.hero.low + "°"
            }
        }

        Item {
            id: illustration
            anchors.right: parent.right
            anchors.rightMargin: 10
            anchors.verticalCenter: parent.verticalCenter
            width: Math.min(121, parent.width * .29)
            height: 90
            property real lift: 0

            SequentialAnimation on lift {
                running: report.running && report.rows.length > 0
                loops: Animation.Infinite
                NumberAnimation { to: -5; duration: 1900; easing.type: Easing.InOutSine }
                NumberAnimation { to: 0; duration: 1900; easing.type: Easing.InOutSine }
            }
            Rectangle {
                anchors.centerIn: parent
                width: Math.min(70, parent.width)
                height: width
                radius: width / 2
                opacity: .30 - illustration.lift / 26
                color: report.night ? "#9dace8" : "#ffffff"
            }
            Image {
                width: Math.min(94, parent.width)
                height: width
                x: (parent.width - width) / 2
                y: (parent.height - height) / 2 + illustration.lift
                sourceSize: Qt.size(192, 192)
                source: report.hero.icon ? "image://tray/sky/" + report.hero.icon : ""
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        Label {
            Layout.fillWidth: true
            text: report.weekly ? "Daily temperature ranges" : "Hourly forecast"
            color: report.dayInk
            font.weight: Font.DemiBold
        }
        Label {
            text: "Precipitation %"
            color: "#465c7a"
            font.pixelSize: 11
        }
    }

    Repeater {
        model: report.rows
        delegate: Rectangle {
            id: row
            required property var modelData
            required property int index
            Layout.fillWidth: true
            implicitHeight: 37
            radius: 13
            color: index % 2 ? "#45f1f7ff" : "#91ffffff"
            Accessible.name: modelData.title + ", " + modelData.detail

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 8
                anchors.rightMargin: 8
                spacing: 5

                Label {
                    Layout.preferredWidth: report.weekly ? 72 : 59
                    text: row.modelData.title
                    textFormat: Text.PlainText
                    color: report.dayInk
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                }
                Image {
                    Layout.preferredWidth: 33
                    Layout.preferredHeight: 33
                    sourceSize: Qt.size(66, 66)
                    source: "image://tray/sky/" + row.modelData.icon
                    Accessible.name: row.modelData.condition
                }
                Label {
                    Layout.preferredWidth: 28
                    visible: report.weekly
                    text: row.modelData.low + "°"
                    horizontalAlignment: Text.AlignRight
                    color: "#43618b"
                    font.pixelSize: 12
                }
                Item {
                    id: track
                    Layout.fillWidth: true
                    Layout.preferredHeight: 14
                    property real progress: 0
                    readonly property real rangeStart: report.position(row.modelData.low)
                    readonly property real rangeEnd: report.position(row.modelData.high)

                    Rectangle {
                        anchors.verticalCenter: parent.verticalCenter
                        width: parent.width
                        height: 6
                        radius: height / 2
                        color: "#bfcee5"
                    }
                    Rectangle {
                        visible: report.weekly
                        anchors.verticalCenter: parent.verticalCenter
                        x: track.width * track.rangeStart
                        width: Math.max(4, track.width * (track.rangeEnd - track.rangeStart) * track.progress)
                        height: 7
                        radius: height / 2
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            GradientStop { position: 0; color: "#559ce2" }
                            GradientStop { position: .55; color: "#8f9bde" }
                            GradientStop { position: 1; color: "#e3a36d" }
                        }
                    }
                    Rectangle {
                        visible: !report.weekly
                        anchors.verticalCenter: parent.verticalCenter
                        x: Math.max(0, (track.width - width) * track.rangeEnd * track.progress)
                        width: 9
                        height: width
                        radius: width / 2
                        color: "#588acb"
                        border.color: "#f6faff"
                    }
                    SequentialAnimation on progress {
                        PauseAnimation { duration: Math.min(row.index, 7) * 24 }
                        NumberAnimation { to: 1; duration: 290; easing.type: Easing.OutCubic }
                    }
                }
                Label {
                    Layout.preferredWidth: 28
                    text: row.modelData.high + "°"
                    horizontalAlignment: Text.AlignRight
                    color: report.dayInk
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                }
                Rectangle {
                    Layout.preferredWidth: 37
                    Layout.preferredHeight: 21
                    radius: height / 2
                    color: row.modelData.precipitation ? "#d0e7fa" : "#e2eaf6"
                    Label {
                        anchors.centerIn: parent
                        text: row.modelData.precipitation + "%"
                        color: "#28496f"
                        font.pixelSize: 11
                    }
                }
            }
        }
    }

    Label {
        color: "#465c7a"
        text: "Weather by Open-Meteo · Locations by GeoNames"
        font.pixelSize: 11
    }
}
