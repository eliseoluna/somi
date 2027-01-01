import QtQuick
import QtQuick.Controls.Basic as Basic

Basic.Button {
    id: button
    property bool selected: false
    hoverEnabled: true
    padding: 7
    font.weight: selected ? Font.DemiBold : Font.Medium
    contentItem: Text {
        text: button.text
        font: button.font
        color: button.enabled ? "#252947" : "#626a87"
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
