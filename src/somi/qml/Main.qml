import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts

ApplicationWindow {
    id: window
    objectName: "mainWindow"
    required property var desktop
    required property var preferences
    required property var activity
    required property var tools
    required property int homeSize

    width: homeSize
    height: homeSize
    minimumWidth: homeSize
    minimumHeight: homeSize
    maximumWidth: homeSize
    maximumHeight: homeSize
    flags: Qt.Window | Qt.FramelessWindowHint
    title: "Somi"
    visible: false
    color: "transparent"
    font.family: "Segoe UI"
    font.pixelSize: 14

    readonly property color ink: "#252947"
    readonly property color secondaryInk: "#424e73"
    property bool closeBlocked: false
    property string page: "home"
    readonly property bool compact: page === "home"
    readonly property int rimMargin: compact ? 22 : 15
    readonly property real sheetWidth: width * 0.70
    property bool expanded: false
    property bool changingPage: false
    property string nextPage: "home"
    property string settingsDestination: ""

    function openPage(target) {
        if (changingPage || target === page)
            return
        if (!visible) {
            settlePage(target)
            return
        }
        nextPage = target
        changingPage = true
        fadePage.start()
    }

    function openPinnedTool(section) {
        if (["calendar", "reminders", "weather"].includes(section)) {
            tools.selectSection(section)
            openPage("tools")
        }
    }

    function settlePage(target) {
        fadePage.stop()
        page = target
        changingPage = false
        pageLayer.opacity = 1
        desktop.resizeForPage(!compact, expanded, false)
        jumpToSettingsSection()
    }

    function jumpToSettingsSection() {
        if (page !== "settings" || !settingsDestination)
            return
        const destination = settingsDestination
        settingsDestination = ""
        Qt.callLater(function() {
            for (let i = 0; i < settingsSections.count; ++i) {
                const section = settingsSections.itemAt(i)
                if (section.modelData.id === destination) {
                    const scrollEnd = settingsView.contentHeight - settingsView.availableHeight
                    settingsView.contentItem.contentY = Math.max(0, Math.min(scrollEnd, section.y))
                    return
                }
            }
        })
    }

    function syncViews() {
        if (activity)
            activity.setVisible(page === "activity" && visible && visibility !== Window.Minimized
                                && (!changingPage || nextPage === "activity"))
        if (tools)
            tools.setVisible(page === "tools" && visible && visibility !== Window.Minimized
                             && (!changingPage || nextPage === "tools"))
    }

    onPageChanged: syncViews()
    onChangingPageChanged: syncViews()
    onVisibilityChanged: syncViews()

    palette.text: ink
    palette.buttonText: ink
    palette.windowText: ink
    palette.base: "#fbfdff"
    palette.button: "#e3e9fa"
    palette.highlight: "#5750a9"

    onClosing: function(event) {
        if (!desktop.trayAvailable()) {
            event.accepted = false
            closeBlocked = true
            if (changingPage || !compact)
                settlePage("home")
        } else {
            closeBlocked = false
            if (changingPage)
                settlePage(nextPage)
        }
    }

    NumberAnimation {
        id: fadePage
        target: pageLayer
        property: "opacity"
        to: 0
        duration: 65
        onFinished: {
            window.page = window.nextPage
            desktop.resizeForPage(!window.compact, window.expanded, true)
        }
    }

    Connections {
        target: desktop
        function onCircleResizeProgress(progress) {
            if (!window.changingPage)
                return
            pageLayer.opacity = Math.max(0, (progress - 0.48) / 0.52)
            if (progress === 1) {
                window.changingPage = false
                window.jumpToSettingsSection()
                const tabs = {"home": homeTab, "activity": activityTab, "tools": toolsTab, "settings": settingsTab}
                const tab = tabs[window.page]
                tab.forceActiveFocus(Qt.TabFocusReason)
            }
        }
    }

    component GlassPill: Rectangle {
        id: pill
        property color tint: "#dce7fa"
        property bool focused: false
        radius: height / 2
        border.color: focused ? "#574fa2" : "#8897b8"
        border.width: focused ? 2 : 1
        gradient: Gradient {
            GradientStop { position: 0; color: "#ffffff" }
            GradientStop { position: 0.4; color: "#f7fbff" }
            GradientStop { position: 0.5; color: pill.tint }
            GradientStop { position: 1; color: "#f0f3ff" }
        }
    }

    component ChromeButton: Basic.Button {
        id: button
        property bool primary: false
        property bool rimmed: false
        hoverEnabled: true
        padding: 12
        font.weight: button.primary ? Font.DemiBold : Font.Medium
        contentItem: Text {
            text: button.text
            font: button.font
            color: button.enabled ? window.ink : "#626a87"
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        background: Item {
            implicitWidth: 108
            implicitHeight: 42
            Rectangle {
                anchors.fill: parent
                visible: button.rimmed
                radius: height / 2
                border.color: button.activeFocus ? "#574fa2" : "#7b8caa"
                border.width: button.activeFocus ? 2 : 1
                gradient: Gradient {
                    GradientStop { position: 0; color: "#8798b6" }
                    GradientStop { position: .16; color: "#e9f4ff" }
                    GradientStop { position: .38; color: "#b0bfd8" }
                    GradientStop { position: .62; color: "#8494b6" }
                    GradientStop { position: .86; color: "#f9fbff" }
                    GradientStop { position: 1; color: "#8b9aba" }
                }
            }
            GlassPill {
                anchors.fill: parent
                anchors.margins: button.rimmed ? Math.max(3, Math.round(button.height * .11)) : 0
                focused: button.activeFocus && !button.rimmed
                tint: {
                    if (!button.enabled)
                        return "#e5e8f4"
                    if (button.down)
                        return "#a6a8e3"
                    if (button.primary)
                        return "#c7b5fb"
                    return button.hovered ? "#b8eafa" : "#dce7fa"
                }
            }
        }
    }

    component OrbitButton: Basic.Button {
        id: action
        required property string glyph
        property int iconSize: 56
        hoverEnabled: true
        implicitWidth: 94
        implicitHeight: 76
        padding: 0

        background: Rectangle {
            radius: 29
            color: action.down ? "#75aad9f7" : action.hovered ? "#80ffffff" : "transparent"
            border.width: action.activeFocus ? 2 : 1
            border.color: action.activeFocus ? "#574fa2" : action.hovered ? "#9db4ce" : "transparent"
        }
        contentItem: ColumnLayout {
            spacing: 2
            Image {
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: action.iconSize
                Layout.preferredHeight: action.iconSize
                sourceSize.width: 112
                sourceSize.height: 112
                source: "image://tray/control/" + action.glyph
                opacity: action.enabled ? 1 : 0.55
            }
            Text {
                Layout.fillWidth: true
                text: action.text
                horizontalAlignment: Text.AlignHCenter
                color: action.enabled ? window.ink : "#626a87"
                font.pixelSize: 12
                font.weight: Font.DemiBold
            }
        }
    }

    component Bubble: Image {
        required property string glassColor
        height: width
        sourceSize.width: 360
        sourceSize.height: 360
        source: "image://tray/bubble/" + glassColor
    }

    component WindowButton: ChromeButton {
        required property string description
        width: 30
        height: width
        padding: 0
        font.pixelSize: 17
        rimmed: true
        Accessible.name: description
        ToolTip.visible: hovered
        ToolTip.delay: 700
        ToolTip.text: description
    }

    background: Item {
        Image {
            anchors.fill: parent
            anchors.margins: window.rimMargin
            sourceSize.width: 1400
            sourceSize.height: 1400
            source: "image://tray/pearl"
        }
    }

    Shortcut {
        sequence: "Escape"
        enabled: window.compact
        onActivated: window.close()
    }

    Item {
        id: pageLayer
        anchors.fill: parent
        enabled: !window.changingPage

        MouseArea {
            visible: window.compact
            anchors.fill: parent
            onPressed: window.startSystemMove()
        }

        MouseArea {
            visible: !window.compact
            anchors.left: parent.left
            anchors.right: parent.right
            height: parent.height * 0.23
            onPressed: window.startSystemMove()
        }

        Label {
            anchors.horizontalCenter: parent.horizontalCenter
            y: window.compact ? 70 : Math.max(52, parent.height * 0.078)
            text: "Somi"
            color: window.ink
            font.pixelSize: 34
            font.weight: Font.Black
            font.italic: true
        }

        ChromeButton {
            id: homeTab
            objectName: "homeTab"
            x: window.compact ? parent.width * .202 - width / 2 : activityTab.x - width - 8
            y: window.compact ? parent.height * .194 - height / 2 : activityTab.y
            width: 77
            height: 34
            rotation: window.compact ? -42 : 0
            rimmed: window.compact
            padding: 0
            text: "Home"
            primary: window.compact
            Accessible.checkable: true
            Accessible.checked: primary
            onClicked: window.openPage("home")
        }

        ChromeButton {
            id: settingsTab
            objectName: "settingsTab"
            x: window.compact ? parent.width * .798 - width / 2 : toolsTab.x + toolsTab.width + 8
            y: window.compact ? parent.height * .194 - height / 2 : activityTab.y
            width: 91
            height: 34
            rotation: window.compact ? 42 : 0
            rimmed: window.compact
            padding: 0
            text: "Settings"
            primary: window.page === "settings"
            Accessible.checkable: true
            Accessible.checked: primary
            onClicked: window.openPage("settings")
        }

        ChromeButton {
            id: activityTab
            objectName: "activityTab"
            x: window.compact ? parent.width / 2 - width - 9 : parent.width / 2 - 90
            y: window.compact ? parent.height - window.rimMargin - height / 2 - 17
                              : Math.max(94, parent.height * 0.145)
            width: 86
            height: 34
            rotation: window.compact ? 14 : 0
            rimmed: window.compact
            padding: 0
            text: "Activity"
            primary: window.page === "activity"
            Accessible.checkable: true
            Accessible.checked: primary
            onClicked: window.openPage("activity")
        }

        ChromeButton {
            id: toolsTab
            objectName: "toolsTab"
            x: activityTab.x + activityTab.width + 8
            y: activityTab.y
            width: 70
            height: 34
            rotation: window.compact ? -14 : 0
            rimmed: window.compact
            padding: 0
            text: "Tools"
            primary: window.page === "tools"
            Accessible.checkable: true
            Accessible.checked: primary
            onClicked: window.openPage("tools")
        }

        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            y: window.rimMargin - 5
            spacing: 7

            WindowButton {
                objectName: "minimizeWindowButton"
                description: "Minimize Somi"
                text: "−"
                onClicked: window.showMinimized()
            }
            WindowButton {
                objectName: "resizeCircleButton"
                visible: !window.compact && (window.expanded || desktop.canExpandSettings())
                description: window.expanded ? "Restore circle size" : "Expand circle"
                text: window.expanded ? "↙" : "↗"
                onClicked: {
                    window.expanded = !window.expanded
                    desktop.resizeForPage(true, window.expanded, true)
                }
            }
            WindowButton {
                objectName: "closeWindowButton"
                description: "Close Somi window"
                text: "×"
                onClicked: window.close()
            }
        }

        ColumnLayout {
            id: homeContent
            visible: window.compact
            anchors.horizontalCenter: parent.horizontalCenter
            y: 118
            width: 286
            spacing: 5

            DesktopOrbit {
                objectName: "homeOrbit"
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: feedback.visible ? 215 : 265
                Layout.preferredHeight: Layout.preferredWidth * 158 / 340
                accent: desktop.accent
                running: window.compact && window.visible && window.visibility !== Window.Minimized
            }

            GlassPill {
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: 263
                Layout.preferredHeight: status.implicitHeight + 17
                tint: desktop.accent

                Label {
                    id: status
                    anchors.centerIn: parent
                    width: parent.width - 18
                    text: desktop.statusText + (desktop.speechMuted ? " · Speech muted" : "")
                    color: window.ink
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                }
            }

            Label {
                id: feedback
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: 220
                text: desktop.feedback && desktop.feedback !== desktop.statusText
                      ? desktop.feedback
                      : window.closeBlocked ? "Use Quit Somi to exit without a tray." : ""
                visible: text.length > 0
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
                color: window.secondaryInk
                font.pixelSize: 12
            }

            RowLayout {
                id: homeActions
                Layout.alignment: Qt.AlignHCenter
                spacing: 0
                OrbitButton {
                    objectName: "listeningButton"
                    glyph: "microphone"
                    text: desktop.listeningLabel
                    enabled: desktop.listeningEnabled
                    onClicked: desktop.toggleListening()
                }
                OrbitButton {
                    objectName: "muteButton"
                    glyph: "speaker"
                    text: desktop.muteLabel
                    enabled: desktop.muteEnabled
                    onClicked: desktop.toggleMute()
                }
                OrbitButton {
                    objectName: "quitButton"
                    glyph: "power"
                    text: "Quit Somi"
                    enabled: desktop.quitEnabled
                    onClicked: desktop.quitSomi()
                }
            }

        }

        Repeater {
            model: ["left", "right"]
            delegate: OrbitButton {
                required property string modelData
                readonly property string section: preferences.pins[modelData] || "none"
                objectName: modelData + "ToolPin"
                visible: window.compact && ["calendar", "reminders", "weather"].includes(section)
                glyph: ["calendar", "reminders", "weather"].includes(section) ? section : "calendar"
                text: section.charAt(0).toUpperCase() + section.slice(1)
                iconSize: 49
                width: 72
                height: 68
                x: parent.width * (modelData === "left" ? .188 : .812) - width / 2
                y: parent.height * .394 - iconSize / 2
                onClicked: window.openPinnedTool(section)
            }
        }

        Activity {
            activity: window.activity
            visible: window.page === "activity"
            anchors.horizontalCenter: parent.horizontalCenter
            width: window.sheetWidth
            y: Math.max(134, parent.height * 0.216)
            height: parent.height * 0.78 - y
        }

        Tools {
            tools: window.tools
            visible: window.page === "tools"
            anchors.horizontalCenter: parent.horizontalCenter
            width: window.sheetWidth
            y: Math.max(134, parent.height * 0.216)
            height: parent.height * (window.tools.section === "weather" ? .826 : .78) - y
            onOpenSettings: {
                window.settingsDestination = "weather"
                window.openPage("settings")
            }
        }

        ColumnLayout {
            visible: window.page === "settings"
            anchors.horizontalCenter: parent.horizontalCenter
            width: window.sheetWidth
            y: Math.max(134, parent.height * 0.216)
            height: parent.height * 0.82 - y
            spacing: 7

            ScrollView {
                id: settingsView
                objectName: "settingsForm"
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentWidth: availableWidth
                clip: true
                topPadding: 14
                bottomPadding: 10
                leftPadding: 22
                rightPadding: 22
                ScrollBar.horizontal: Basic.ScrollBar { policy: ScrollBar.AlwaysOff }
                ScrollBar.vertical: Basic.ScrollBar {
                    parent: settingsView
                    x: settingsView.width - 15
                    y: 24
                    width: 7
                    height: settingsView.height - 48
                    padding: 1
                    policy: ScrollBar.AlwaysOn
                    background: Rectangle {
                        radius: width / 2
                        color: "#2f839ac7"
                    }
                    contentItem: Rectangle {
                        radius: width / 2
                        color: "#7c84b0"
                    }
                }

                background: Rectangle {
                    radius: 30
                    border.color: "#b1b9da"
                    gradient: Gradient {
                        GradientStop { position: 0; color: "#defbfcff" }
                        GradientStop { position: 0.64; color: "#bdedf3ff" }
                        GradientStop { position: 1; color: "#d3ede3fa" }
                    }
                }

                ColumnLayout {
                    width: settingsView.availableWidth
                    spacing: 20

                    Repeater {
                        id: settingsSections
                        model: preferences.sections
                        delegate: ColumnLayout {
                            id: section
                            required property var modelData
                            Layout.fillWidth: true
                            spacing: 10

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8
                                Bubble {
                                    Layout.preferredWidth: 25
                                    Layout.preferredHeight: 25
                                    glassColor: "b29be8ff"
                                }
                                Label {
                                    text: section.modelData.title
                                    font.pixelSize: 19
                                    font.weight: Font.DemiBold
                                    color: window.ink
                                }
                                Rectangle {
                                    Layout.fillWidth: true
                                    Layout.leftMargin: 8
                                    Layout.preferredHeight: 1
                                    color: "#9cabce"
                                }
                            }
                            Repeater {
                                model: section.modelData.fields
                                delegate: RowLayout {
                                    id: row
                                    required property var modelData
                                    readonly property string fieldId: modelData.id
                                    readonly property var value: preferences.values[fieldId]
                                    readonly property bool overridden: !!preferences.overrides[fieldId]
                                    Layout.fillWidth: true
                                    spacing: 18

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        Layout.preferredWidth: 330
                                        spacing: 3
                                        Label {
                                            Layout.fillWidth: true
                                            text: row.modelData.label
                                            color: window.ink
                                            wrapMode: Text.WordWrap
                                        }
                                        Label {
                                            Layout.fillWidth: true
                                            visible: text.length > 0
                                            text: row.modelData.help
                                            color: window.secondaryInk
                                            wrapMode: Text.WordWrap
                                        }
                                        Label {
                                            visible: row.overridden
                                            text: "Set by environment"
                                            color: window.secondaryInk
                                        }
                                    }
                                    Loader {
                                        Layout.fillWidth: true
                                        Layout.preferredWidth: 230
                                        enabled: preferences.editable && !row.overridden
                                        sourceComponent: row.modelData.kind === "bool" ? toggleEditor
                                                       : row.modelData.kind === "choice" ? choiceEditor
                                                       : textEditor
                                    }
                                    Component {
                                        id: toggleEditor
                                        Basic.Switch {
                                            id: toggle
                                            objectName: row.fieldId
                                            Accessible.name: row.modelData.label
                                            checked: !!row.value
                                            text: checked ? "On" : "Off"
                                            onToggled: preferences.edit(row.fieldId, checked)
                                            indicator: GlassPill {
                                                x: toggle.leftPadding
                                                y: (toggle.height - height) / 2
                                                implicitWidth: 54
                                                implicitHeight: 28
                                                focused: toggle.activeFocus
                                                tint: toggle.checked ? "#9ce7ef" : "#c2c7dd"
                                                opacity: toggle.enabled ? 1 : 0.6

                                                GlassPill {
                                                    width: 22
                                                    height: 22
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    x: toggle.checked ? parent.width - width - 3 : 3
                                                    tint: "#b4bedb"
                                                }
                                            }
                                        }
                                    }
                                    Component {
                                        id: choiceEditor
                                        Basic.ComboBox {
                                            id: choice
                                            objectName: row.fieldId
                                            Accessible.name: row.modelData.label
                                            model: {
                                                const options = row.modelData.options
                                                const value = row.value
                                                return value === undefined || options.indexOf(value) !== -1
                                                       ? options : [value].concat(options)
                                            }
                                            currentIndex: row.value === undefined ? -1 : model.indexOf(row.value)
                                            onActivated: preferences.edit(row.fieldId, currentText)
                                            leftPadding: 14
                                            rightPadding: 33
                                            background: GlassPill {
                                                implicitHeight: 39
                                                focused: choice.activeFocus
                                                tint: choice.hovered ? "#c2b7f6" : "#d8d4f8"
                                                opacity: choice.enabled ? 1 : 0.6
                                            }
                                            indicator: Text {
                                                x: choice.width - width - 13
                                                y: (choice.height - height) / 2
                                                text: "▾"
                                                color: window.secondaryInk
                                            }
                                        }
                                    }
                                    Component {
                                        id: textEditor
                                        Basic.TextField {
                                            id: field
                                            objectName: row.fieldId
                                            Accessible.name: row.modelData.label
                                            text: row.value === undefined ? "" : String(row.value)
                                            inputMethodHints: row.modelData.kind === "int"
                                                              ? Qt.ImhDigitsOnly : Qt.ImhNone
                                            onTextEdited: preferences.edit(row.fieldId, text)
                                            leftPadding: 14
                                            rightPadding: 14
                                            background: GlassPill {
                                                implicitHeight: 39
                                                focused: field.activeFocus
                                                tint: "#e1edfa"
                                                opacity: field.enabled ? 1 : 0.6
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
            RowLayout {
                Layout.alignment: Qt.AlignHCenter
                spacing: 8
                ChromeButton {
                    objectName: "reloadSettingsButton"
                    text: "Reload"
                    onClicked: preferences.reload()
                }
                ChromeButton {
                    objectName: "saveSettingsButton"
                    text: "Save settings"
                    primary: true
                    enabled: preferences.editable && preferences.dirty
                    onClicked: preferences.save()
                }
            }
            Label {
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: window.width * 0.62
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
                color: window.secondaryInk
                font.pixelSize: 12
                text: preferences.message || "Restart Somi to apply all saved settings."
            }
        }
    }
}
