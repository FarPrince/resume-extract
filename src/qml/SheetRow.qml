import QtQuick
import "."
import QtQuick.Layouts
import QtQuick.Shapes

// One display row of the sheet: a section header, a column-header row,
// a data row (table or list), or an empty-section hint.
Item {
    id: row
    required property int index
    required property string type
    required property string sectionId
    required property string title
    required property int count
    required property bool repeatable
    required property bool canDelete
    required property string addLabel
    required property var cells
    required property bool roundTop
    required property bool roundBottom
    required property int rowNumber
    required property string text
    required property string entryLabel

    readonly property real margin: 24
    readonly property real cellW: (view.width - 2 * margin) / view.cols
    readonly property var view: ListView.view

    width: view.width
    height: type === "section" ? 84
          : type === "entry" ? 60
          : type === "empty" ? 56
          : grid.implicitHeight

    // ---------------------------------------------------------------- section header
    Rectangle {
        visible: row.type === "section"
        x: row.margin
        y: 28
        width: row.view.width - 2 * row.margin
        height: 52
        radius: Theme.cornerXL
        color: Theme.primaryContainer

        Text {
            id: sectionTitle
            anchors.verticalCenter: parent.verticalCenter
            x: 24
            text: row.title
            font.pixelSize: Theme.headlineSmall
            font.weight: Theme.weightEmphasized
            color: Theme.fgPrimaryContainer
        }
        Rectangle {
            anchors.verticalCenter: parent.verticalCenter
            x: sectionTitle.x + sectionTitle.width + 14
            width: countText.implicitWidth + 20
            height: 26
            radius: 13
            color: Theme.primary
            Text {
                id: countText
                anchors.centerIn: parent
                text: row.count
                font.pixelSize: Theme.labelSmall
                font.weight: Theme.weightEmphasized
                color: Theme.fgPrimary
            }
        }
        Row {
            anchors.right: parent.right
            anchors.rightMargin: 8
            anchors.verticalCenter: parent.verticalCenter
            spacing: 8
            Pill {
                label: row.addLabel
                hint: "Ctrl+N"
                filled: true
                onClicked: ctl.addToSection(row.sectionId)
            }
            Pill {
                visible: row.canDelete
                label: "Delete section"
                danger: true
                onClicked: ctl.deleteSection(row.sectionId)
            }
        }
    }

    // ---------------------------------------------------------------- entry header
    Rectangle {
        visible: row.type === "entry"
        x: row.margin
        y: 16
        width: row.view.width - 2 * row.margin
        height: 44
        topLeftRadius: Theme.cornerL
        topRightRadius: Theme.cornerL
        color: Theme.secondaryContainer
        border.width: 1
        border.color: Theme.outlineVariant
        Text {
            anchors.verticalCenter: parent.verticalCenter
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 16
            anchors.rightMargin: 16
            text: row.title
            elide: Text.ElideRight
            font.pixelSize: Theme.titleMedium
            font.weight: Theme.weightEmphasized
            color: Theme.fgSecondaryContainer
        }
    }

    // ---------------------------------------------------------------- empty hint
    Text {
        visible: row.type === "empty"
        x: row.margin + 24
        anchors.verticalCenter: parent.verticalCenter
        text: row.text
        font.pixelSize: Theme.bodyMedium
        font.italic: true
        color: Theme.fgSurfaceVariant
    }

    // ---------------------------------------------------------------- cells
    RowLayout {
        id: grid
        visible: row.type === "cell"
        x: row.margin
        spacing: 0

        Repeater {
            model: grid.visible ? row.cells : []
            delegate: Rectangle {
                id: cell
                required property var modelData
                required property int index

                readonly property bool isCursor: !!ctl && ctl.curRow === row.index && ctl.curCol === index
                readonly property bool isFirst: index === 0
                readonly property bool isLast: index === row.cells.length - 1
                property real editHeight: 0

                Layout.preferredWidth: row.cellW
                Layout.fillHeight: true
                implicitHeight: Math.max(64, labelText.implicitHeight + valueText.implicitHeight + 28,
                                         !!ctl && ctl.editing && isCursor ? editHeight : 0)

                topLeftRadius: row.roundTop && isFirst ? Theme.cornerL : 0
                topRightRadius: row.roundTop && isLast ? Theme.cornerL : 0
                bottomLeftRadius: row.roundBottom && isFirst ? Theme.cornerL : 0
                bottomRightRadius: row.roundBottom && isLast ? Theme.cornerL : 0

                color: modelData.match ? Theme.tertiaryContainer : Theme.surfaceContainerLow

                // overlays inside a rounded corner keep a matching curve
                function innerRadius(r) { return r > 0 ? r - 1 : Theme.cornerM }

                // outline: follows this cell's rounded corners. It reaches 1px into the
                // left and upper neighbors so shared edges stay a single line.
                Rectangle {
                    anchors.fill: parent
                    anchors.leftMargin: cell.isFirst ? 0 : -1
                    anchors.topMargin: row.roundTop ? 0 : -1
                    color: "transparent"
                    border.width: 1
                    border.color: Theme.outlineVariant
                    topLeftRadius: cell.topLeftRadius
                    topRightRadius: cell.topRightRadius
                    bottomLeftRadius: cell.bottomLeftRadius
                    bottomRightRadius: cell.bottomRightRadius
                }

                Column {
                    anchors.fill: parent
                    anchors.margins: 12
                    anchors.topMargin: 10
                    spacing: 3
                    Text {
                        id: labelText
                        width: parent.width
                        text: cell.modelData.label
                        elide: Text.ElideRight
                        font.pixelSize: Theme.labelSmall
                        font.weight: Theme.weightEmphasized
                        color: cell.modelData.match ? Theme.fgTertiaryContainer : Theme.fgSurfaceVariant
                    }
                    Text {
                        id: valueText
                        width: parent.width
                        wrapMode: Text.Wrap
                        text: cell.modelData.text === "" ? "\u2014" : cell.modelData.text
                        font.pixelSize: Theme.bodyMedium
                        color: cell.modelData.text === "" ? Theme.outline
                             : cell.modelData.match ? Theme.fgTertiaryContainer : Theme.fgSurface
                    }
                }

                // edited-cell corner marker (like a spreadsheet comment flag)
                Shape {
                    visible: cell.modelData.source === "manual" && cell.modelData.text !== ""
                    anchors.top: parent.top
                    anchors.right: parent.right
                    width: 12; height: 12
                    ShapePath {
                        fillColor: Theme.tertiary
                        strokeColor: "transparent"
                        startX: 0; startY: 0
                        PathLine { x: 12; y: 0 }
                        PathLine { x: 12; y: 12 }
                        PathLine { x: 0; y: 0 }
                    }
                }

                // selection: spring-in rounded ring; bolder while the grid has keyboard focus
                Rectangle {
                    anchors.fill: parent
                    anchors.margins: 1
                    topLeftRadius: cell.innerRadius(cell.topLeftRadius)
                    topRightRadius: cell.innerRadius(cell.topRightRadius)
                    bottomLeftRadius: cell.innerRadius(cell.bottomLeftRadius)
                    bottomRightRadius: cell.innerRadius(cell.bottomRightRadius)
                    color: Qt.alpha(Theme.primary, ctl.mode === "grid" ? 0.10 : 0.05)
                    border.width: ctl.mode === "grid" ? 3 : 2
                    border.color: Qt.alpha(Theme.primary, ctl.mode === "grid" ? 1 : 0.55)
                    opacity: cell.isCursor ? 1 : 0
                    scale: cell.isCursor ? 1 : 0.9
                    visible: opacity > 0.01
                    Behavior on opacity { NumberAnimation { duration: 90 } }
                    Behavior on scale { SpringAnimation { spring: Theme.springStiffness; damping: Theme.springDamping } }
                }

                // "copied" flash
                Rectangle {
                    id: flash
                    anchors.fill: parent
                    anchors.margins: 1
                    topLeftRadius: cell.innerRadius(cell.topLeftRadius)
                    topRightRadius: cell.innerRadius(cell.topRightRadius)
                    bottomLeftRadius: cell.innerRadius(cell.bottomLeftRadius)
                    bottomRightRadius: cell.innerRadius(cell.bottomRightRadius)
                    color: Theme.tertiary
                    opacity: 0
                    SequentialAnimation {
                        id: flashAnim
                        NumberAnimation { target: flash; property: "opacity"; to: 0.35; duration: 70 }
                        NumberAnimation { target: flash; property: "opacity"; to: 0; duration: 380; easing.type: Easing.OutCubic }
                    }
                }
                Connections {
                    target: ctl
                    function onFlashChanged() {
                        if (ctl.flashRow === row.index && ctl.flashCol === cell.index)
                            flashAnim.restart()
                    }
                }

                MouseArea {
                    anchors.fill: parent
                    acceptedButtons: Qt.LeftButton | Qt.RightButton
                    onPressed: (m) => {
                        if (m.button === Qt.RightButton) ctl.copyCell(row.index, cell.index)
                        else ctl.selectCell(row.index, cell.index)
                    }
                    onDoubleClicked: (m) => { if (m.button === Qt.LeftButton) ctl.startEdit() }
                }

                // inline editor
                Loader {
                    anchors.fill: parent
                    active: !!ctl && ctl.editing && cell.isCursor
                    z: 20
                    sourceComponent: Rectangle {
                        topLeftRadius: cell.innerRadius(cell.topLeftRadius)
                        topRightRadius: cell.innerRadius(cell.topRightRadius)
                        bottomLeftRadius: cell.innerRadius(cell.bottomLeftRadius)
                        bottomRightRadius: cell.innerRadius(cell.bottomRightRadius)
                        color: Theme.surfaceContainerLowest
                        border.width: 3
                        border.color: Theme.primary
                        TextEdit {
                            id: editor
                            anchors.fill: parent
                            anchors.margins: 12
                            text: ctl.editText
                            wrapMode: TextEdit.Wrap
                            selectByMouse: true
                            font.pixelSize: Theme.bodyMedium
                            color: Theme.fgSurface
                            selectionColor: Theme.primaryContainer
                            selectedTextColor: Theme.fgPrimaryContainer
                            onContentHeightChanged: cell.editHeight = contentHeight + 40
                            Component.onCompleted: { forceActiveFocus(); selectAll() }
                            Keys.onPressed: (e) => {
                                if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) {
                                    ctl.commitEdit(editor.text); e.accepted = true
                                } else if (e.key === Qt.Key_Escape) {
                                    ctl.cancelEdit(); e.accepted = true
                                } else if (e.key === Qt.Key_Tab) {
                                    ctl.commitEditAndMove(editor.text); e.accepted = true
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
