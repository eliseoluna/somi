import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts

ColumnLayout {
    id: view
    required property var tools
    signal openSettings()

    readonly property bool calendar: tools.section === "calendar"
    readonly property bool reminders: tools.section === "reminders"
    readonly property bool weather: tools.section === "weather"
    property bool disconnecting: false
    property var pendingCancel: null
    spacing: 9

    function select(section) {
        disconnecting = false
        pendingCancel = null
        scroller.contentItem.contentY = 0
        tools.selectSection(section)
    }

    function previewCancel(item) {
        pendingCancel = item
        Qt.callLater(function() {
            if (view.pendingCancel)
                scroller.contentItem.contentY = Math.max(0, scroller.contentHeight - scroller.availableHeight)
        })
    }

    component Reading: Label {
        Layout.fillWidth: true
        color: "#252947"
        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }

    component Note: Reading {
        color: "#424e73"
        font.pixelSize: 13
    }

    component Field: Basic.TextField {
        id: field
        Layout.fillWidth: true
        leftPadding: 12
        rightPadding: 12
        background: Rectangle {
            implicitHeight: 34
            radius: height / 2
            color: "#eaf2ff"
            border.color: field.activeFocus ? "#574fa2" : "#a1adce"
            border.width: field.activeFocus ? 2 : 1
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 6
        Repeater {
            model: [{key: "calendar", label: "Calendar"}, {key: "reminders", label: "Reminders"},
                    {key: "weather", label: "Weather"}]
            delegate: SectionPill {
                required property var modelData
                objectName: modelData.key + "Tab"
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                text: modelData.label
                selected: tools.section === modelData.key
                Accessible.checkable: true
                Accessible.checked: selected
                onClicked: view.select(modelData.key)
            }
        }
    }

    ScrollView {
        id: scroller
        Layout.fillWidth: true
        Layout.fillHeight: true
        contentWidth: availableWidth
        leftPadding: 17
        rightPadding: 20
        topPadding: 12
        bottomPadding: 12
        clip: true
        ScrollBar.horizontal: Basic.ScrollBar { policy: ScrollBar.AlwaysOff }
        ScrollBar.vertical: Basic.ScrollBar {
            parent: scroller
            x: scroller.width - 13
            y: 20
            width: 7
            height: scroller.height - 40
            padding: 1
            policy: size < 1 ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff
            background: Rectangle { radius: width / 2; color: "#2f839ac7" }
            contentItem: Rectangle { radius: width / 2; color: "#7c84b0" }
        }
        background: Rectangle {
            radius: 29
            border.color: "#b1b9da"
            gradient: Gradient {
                GradientStop { position: 0; color: "#defbfcff" }
                GradientStop { position: 1; color: "#d3ede3fa" }
            }
        }

        ColumnLayout {
            width: scroller.availableWidth
            spacing: 9

            RowLayout {
                Layout.fillWidth: true
                visible: view.calendar
                Reading { text: "Google Calendar · Read-only"; font.weight: Font.DemiBold }
                SectionPill {
                    objectName: "connectCalendarButton"
                    text: tools.calendarState === "reconnect" || tools.calendarState === "connected"
                          ? "Reconnect" : "Connect"
                    enabled: !tools.busy
                    onClicked: tools.calendarAccount("connect")
                }
                SectionPill {
                    visible: tools.calendarState !== "disconnected"
                    text: "Disconnect"
                    enabled: !tools.busy
                    onClicked: view.disconnecting = true
                }
            }
            RowLayout {
                Layout.fillWidth: true
                visible: view.calendar
                SectionPill {
                    objectName: "calendarWeekButton"
                    text: "Week"
                    selected: !tools.monthly
                    enabled: !tools.busy
                    onClicked: tools.setMonthly(false)
                }
                SectionPill {
                    objectName: "calendarMonthButton"
                    text: "Month"
                    selected: tools.monthly
                    enabled: !tools.busy
                    onClicked: tools.setMonthly(true)
                }
                SectionPill {
                    Layout.preferredWidth: 34
                    text: "‹"
                    Accessible.name: tools.monthly ? "Previous month" : "Previous week"
                    enabled: !tools.busy && tools.offset > -52
                    onClicked: tools.move(-1)
                }
                Reading {
                    text: tools.calendarRange || (tools.monthly ? "Calendar month" : "Calendar week")
                    horizontalAlignment: Text.AlignHCenter
                }
                SectionPill {
                    Layout.preferredWidth: 34
                    text: "›"
                    Accessible.name: tools.monthly ? "Next month" : "Next week"
                    enabled: !tools.busy && tools.offset < 52
                    onClicked: tools.move(1)
                }
                SectionPill {
                    objectName: "refreshToolButton"
                    text: tools.calendarRange ? "Refresh" : "Load agenda"
                    enabled: !tools.busy
                    onClicked: tools.refresh()
                }
            }
            RowLayout {
                Layout.fillWidth: true
                visible: view.calendar && view.disconnecting
                Reading { text: "Remove Somi’s Google Calendar access?" }
                SectionPill {
                    text: "Keep"
                    onClicked: view.disconnecting = false
                }
                SectionPill {
                    objectName: "confirmDisconnectButton"
                    text: "Disconnect"
                    enabled: !tools.busy
                    onClicked: {
                        view.disconnecting = false
                        tools.calendarAccount("disconnect")
                    }
                }
            }
            GridLayout {
                objectName: "calendarMonthGrid"
                visible: view.calendar && tools.monthly && tools.monthDays.length > 0
                Layout.fillWidth: true
                columns: 7
                uniformCellWidths: true
                columnSpacing: 3
                rowSpacing: 2
                Repeater {
                    model: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
                    delegate: Note {
                        required property string modelData
                        text: modelData
                        horizontalAlignment: Text.AlignHCenter
                    }
                }
                Repeater {
                    model: view.calendar && tools.monthly ? tools.monthDays : []
                    delegate: Item {
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        Layout.preferredHeight: 26
                        SectionPill {
                            anchors.fill: parent
                            visible: parent.modelData.day !== ""
                            padding: 0
                            text: parent.modelData.day + (parent.modelData.count ? " ·" : "")
                            selected: parent.modelData.date === tools.selectedDate
                            Accessible.name: parent.modelData.date + ", " + parent.modelData.count + " events"
                            onClicked: tools.selectDate(parent.modelData.date)
                        }
                    }
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                visible: view.reminders
                spacing: 6
                RowLayout {
                    Layout.fillWidth: true
                    SectionPill {
                        objectName: "refreshRemindersButton"
                        text: "Refresh"
                        enabled: !tools.busy
                        onClicked: {
                            view.pendingCancel = null
                            tools.refresh()
                        }
                    }
                    SectionPill {
                        text: "Reminder"
                        selected: !timerMode.selected
                        onClicked: timerMode.selected = false
                    }
                    SectionPill {
                        id: timerMode
                        objectName: "selectTimerButton"
                        text: "Timer"
                        onClicked: selected = true
                    }
                }
                Field {
                    id: reminderLabel
                    objectName: "reminderLabel"
                    Accessible.name: "Item name"
                    maximumLength: 160
                    placeholderText: timerMode.selected ? "Timer name (optional)" : "Reminder name"
                }
                RowLayout {
                    Layout.fillWidth: true
                    Field {
                        id: reminderWhen
                        objectName: "reminderWhen"
                        Accessible.name: timerMode.selected ? "Timer duration" : "Reminder time"
                        maximumLength: 120
                        placeholderText: timerMode.selected ? "10 minutes" : "Tomorrow at 9 am"
                    }
                    SectionPill {
                        objectName: "addReminderButton"
                        text: "Add"
                        enabled: !tools.busy && reminderWhen.text.trim().length > 0
                                 && (timerMode.selected || reminderLabel.text.trim().length > 0)
                        onClicked: {
                            view.pendingCancel = null
                            tools.addAlert(timerMode.selected ? "timer" : "reminder",
                                           reminderLabel.text, reminderWhen.text)
                        }
                    }
                }
                Note {
                    visible: !timerMode.selected
                    text: 'Also accepts “in 10 minutes” and “every Monday at 9 am”.'
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                visible: view.weather
                spacing: 7
                Field {
                    id: city
                    objectName: "weatherCity"
                    Accessible.name: "City, state or region, and country. Press Enter to search, or leave blank for home."
                    maximumLength: 196
                    placeholderText: "City, state, country · Enter to search"
                    onAccepted: tools.fetchWeather(text, tools.weatherMode)
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Repeater {
                        model: ["Today", "Week"]
                        delegate: SectionPill {
                            required property string modelData
                            objectName: "weather" + modelData + "Button"
                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            padding: 4
                            text: modelData
                            selected: tools.weatherMode === modelData.toLowerCase()
                            Accessible.checkable: true
                            Accessible.checked: selected
                            onClicked: tools.fetchWeather(city.text, modelData.toLowerCase())
                        }
                    }
                    SectionPill {
                        objectName: "weatherSettingsButton"
                        text: "Weather settings"
                        onClicked: view.openSettings()
                    }
                }
                Note {
                    visible: tools.message.length > 0 || tools.busy
                    text: tools.message || "Loading forecast…"
                }
                WeatherForecast {
                    Layout.fillWidth: true
                    visible: tools.location.length > 0
                    running: visible && Window.window && Window.window.visibility !== Window.Minimized
                    weekly: tools.weatherMode === "week"
                    rows: tools.weatherRows
                    hero: tools.weatherHero
                    location: tools.location
                    home: tools.homeForecast
                }
            }

            Note {
                visible: !view.weather && (tools.message.length > 0 || tools.busy)
                text: tools.message || "Loading…"
            }
            Note {
                visible: !tools.busy && !tools.message
                         && (view.reminders || (view.calendar && tools.calendarState === "connected" && tools.calendarRange))
                         && !agenda.model.length
                text: view.calendar ? (tools.monthly ? "No events on this day." : "No events this week.")
                                    : "No timers or reminders on this page."
            }
            Repeater {
                id: agenda
                model: view.weather ? [] : view.calendar && tools.monthly
                       ? tools.rows.filter(row => row.days.includes(tools.selectedDate)) : tools.rows
                delegate: RowLayout {
                    id: item
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: 9
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Reading { text: item.modelData.title; font.weight: Font.DemiBold }
                        Note { text: item.modelData.timing }
                    }
                    SectionPill {
                        objectName: "cancelReminderButton"
                        visible: view.reminders
                        text: "Cancel"
                        enabled: !tools.busy && !view.pendingCancel
                        onClicked: view.previewCancel(item.modelData)
                    }
                }
            }
            ColumnLayout {
                visible: view.reminders && view.pendingCancel !== null
                Layout.fillWidth: true
                Reading { text: view.pendingCancel ? "Cancel “" + view.pendingCancel.title + "”?" : "" }
                RowLayout {
                    SectionPill {
                        text: "Keep"
                        onClicked: view.pendingCancel = null
                    }
                    SectionPill {
                        objectName: "confirmCancelButton"
                        text: "Confirm cancel"
                        enabled: !tools.busy
                        onClicked: {
                            const item = view.pendingCancel
                            view.pendingCancel = null
                            if (item)
                                tools.cancelAlert(item.id, item.due)
                        }
                    }
                }
            }
            RowLayout {
                visible: view.reminders && (tools.offset > 0 || tools.hasMore)
                SectionPill {
                    text: "Previous"
                    enabled: !tools.busy && tools.offset > 0
                    onClicked: {
                        view.pendingCancel = null
                        tools.move(-1)
                    }
                }
                SectionPill {
                    text: "Next"
                    enabled: !tools.busy && tools.hasMore
                    onClicked: {
                        view.pendingCancel = null
                        tools.move(1)
                    }
                }
            }
        }
    }
}
