import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts

ColumnLayout {
    id: view
    required property var activity

    readonly property string section: activity.section
    readonly property color ink: "#252947"
    readonly property color secondaryInk: "#424e73"
    property bool showFacts: false
    spacing: 9

    function resetScroll() {
        if (scroller && scroller.contentItem)
            scroller.contentItem.contentY = 0
    }
    onSectionChanged: resetScroll()
    onShowFactsChanged: resetScroll()

    component ActivityButton: Basic.Button {
        id: button
        property bool selected: false
        hoverEnabled: true
        padding: 7
        font.weight: selected ? Font.DemiBold : Font.Medium
        contentItem: Text {
            text: button.text
            font: button.font
            color: view.ink
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            implicitHeight: 34
            radius: height / 2
            border.color: button.activeFocus ? "#574fa2" : "#a1adce"
            border.width: button.activeFocus ? 2 : 1
            gradient: Gradient {
                GradientStop { position: 0; color: "#ffffff" }
                GradientStop { position: 0.4; color: "#f7fbff" }
                GradientStop {
                    position: 0.53
                    color: button.selected ? "#c7b5fb" : button.hovered ? "#b8eafa" : "#dce7fa"
                }
                GradientStop { position: 1; color: "#f0f3ff" }
            }
        }
    }

    component Reading: Label {
        Layout.fillWidth: true
        color: view.ink
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
    }

    component Note: Reading {
        color: view.secondaryInk
        font.pixelSize: 13
    }

    component Heading: Reading {
        font.pixelSize: 17
        font.weight: Font.DemiBold
    }

    component Exchange: Rectangle {
        id: exchange
        required property var turn
        Layout.fillWidth: true
        implicitHeight: lines.implicitHeight + 24
        radius: 18
        color: "#a8ffffff"
        border.color: "#b8c3df"

        ColumnLayout {
            id: lines
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 12
            spacing: 3

            Note { text: "You"; font.weight: Font.DemiBold }
            Reading { text: exchange.turn.question }
            Note { text: "Somi"; font.weight: Font.DemiBold; Layout.topMargin: 5 }
            Reading { text: exchange.turn.answer }
        }
    }

    component Entry: ColumnLayout {
        property alias title: name.text
        property alias value: entryValue.text
        Layout.fillWidth: true
        spacing: 3

        Note {
            id: name
            font.weight: Font.DemiBold
        }
        Reading { id: entryValue }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 6

        Repeater {
            model: [
                {id: "conversation", label: "Conversation"},
                {id: "memory", label: "Memory"},
                {id: "developer", label: "Developer"}
            ]
            delegate: ActivityButton {
                required property var modelData
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                objectName: modelData.id + "Tab"
                text: modelData.label
                selected: view.section === modelData.id
                Accessible.checkable: true
                Accessible.checked: selected
                onClicked: activity.selectSection(modelData.id)
            }
        }
    }

    ScrollView {
        id: scroller
        Layout.fillWidth: true
        Layout.fillHeight: true
        contentWidth: availableWidth
        clip: true
        topPadding: 14
        bottomPadding: 14
        leftPadding: 20
        rightPadding: 23
        ScrollBar.horizontal: Basic.ScrollBar { policy: ScrollBar.AlwaysOff }
        ScrollBar.vertical: Basic.ScrollBar {
            parent: scroller
            x: scroller.width - 15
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
            spacing: 10

            Heading {
                visible: view.section === "conversation"
                text: "Current conversation"
            }
            Note {
                visible: view.section === "conversation"
                text: activity.conversationMessage || (activity.conversation.length
                      ? "Recent completed exchanges from this session."
                      : "Completed exchanges will appear here.")
            }
            Repeater {
                model: view.section === "conversation" ? activity.conversation : []
                delegate: Exchange {
                    required property var modelData
                    turn: modelData
                }
            }

            RowLayout {
                Layout.fillWidth: true
                visible: view.section === "memory"
                spacing: 5
                ActivityButton {
                    Layout.fillWidth: true
                    text: "Saved chats"
                    selected: !view.showFacts
                    onClicked: view.showFacts = false
                }
                ActivityButton {
                    Layout.fillWidth: true
                    text: "Facts"
                    selected: view.showFacts
                    onClicked: view.showFacts = true
                }
                ActivityButton {
                    objectName: "refreshMemoryButton"
                    text: "Refresh"
                    onClicked: activity.refresh()
                }
            }
            Note {
                visible: view.section === "memory" && text.length > 0
                text: activity.memoryMessage
            }
            Note {
                visible: view.section === "memory" && !view.showFacts
                text: activity.savedTurns.length ? "Recent exchanges in the local archive."
                                                : "No saved exchanges to display."
            }
            Repeater {
                model: view.section === "memory" && !view.showFacts ? activity.savedTurns : []
                delegate: Exchange {
                    required property var modelData
                    turn: modelData
                }
            }
            Note {
                visible: view.section === "memory" && view.showFacts
                text: activity.facts.length ? "Facts from your local facts.toml."
                                            : "No facts found in facts.toml."
            }
            Repeater {
                model: view.section === "memory" && view.showFacts ? activity.facts : []
                delegate: Entry {
                    required property var modelData
                    title: modelData.name
                    value: modelData.value
                }
            }

            Heading {
                visible: view.section === "developer"
                text: "Local diagnostics"
            }
            Note {
                visible: view.section === "developer"
                text: "Show core state changes and the latest turn timings. Diagnostics turn off when you leave this tab."
            }
            ActivityButton {
                visible: view.section === "developer"
                objectName: "toggleDeveloperButton"
                text: activity.developerEnabled ? "Stop diagnostics" : "Enable diagnostics"
                selected: activity.developerEnabled
                onClicked: activity.setDeveloperEnabled(!activity.developerEnabled)
            }
            Note {
                visible: view.section === "developer" && activity.developerEnabled && text.length > 0
                text: activity.developerMessage || (activity.diagnostics.length ? "" : "Waiting for the core…")
            }
            Repeater {
                model: view.section === "developer" ? activity.diagnostics : []
                delegate: Entry {
                    required property var modelData
                    title: modelData.label
                    value: modelData.value
                }
            }
        }
    }
}
