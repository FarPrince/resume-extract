import QtQuick
import "."

// M3 Expressive button: pill shape that morphs to a rounded square while pressed.
Rectangle {
    id: pill
    property string label: ""
    property string hint: ""
    property bool filled: false      // filled = primary, otherwise tonal
    property bool danger: false
    signal clicked()

    implicitHeight: 40
    implicitWidth: row.implicitWidth + 40
    radius: mouse.pressed ? Theme.cornerM : height / 2
    color: danger ? Theme.errorContainer
         : filled ? Theme.primary : Theme.secondaryContainer
    scale: mouse.pressed ? 0.96 : 1.0

    Behavior on radius { SpringAnimation { spring: Theme.springStiffness; damping: Theme.springDamping } }
    Behavior on scale { SpringAnimation { spring: Theme.springStiffness; damping: Theme.springDamping } }

    Rectangle {
        anchors.fill: parent
        radius: parent.radius
        color: pill.danger ? Theme.fgErrorContainer : pill.filled ? Theme.fgPrimary : Theme.fgSecondaryContainer
        opacity: mouse.pressed ? 0.12 : mouse.containsMouse ? 0.08 : 0
    }

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 8
        Text {
            text: pill.label
            font.pixelSize: Theme.labelLarge
            font.weight: Theme.weightEmphasized
            color: pill.danger ? Theme.fgErrorContainer : pill.filled ? Theme.fgPrimary : Theme.fgSecondaryContainer
            anchors.verticalCenter: parent.verticalCenter
        }
        Text {
            visible: pill.hint !== ""
            text: pill.hint
            font.pixelSize: Theme.labelSmall
            color: pill.danger ? Theme.fgErrorContainer : pill.filled ? Theme.fgPrimary : Theme.fgSecondaryContainer
            opacity: 0.7
            anchors.verticalCenter: parent.verticalCenter
        }
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: pill.clicked()
    }
}
