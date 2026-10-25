import QtQuick
import "."
import QtQuick.Layouts
import QtQuick.Dialogs

// Modal overlay hosting the settings, shortcuts and prompt dialogs.
Item {
    id: overlay
    visible: ctl.dialog !== ""

    onVisibleChanged: if (visible) overlay.forceActiveFocus()
    Keys.onEscapePressed: ctl.closeDialog()

    Rectangle {
        anchors.fill: parent
        color: Theme.scrim
        opacity: overlay.visible ? 0.40 : 0
        Behavior on opacity { NumberAnimation { duration: 150 } }
        MouseArea { anchors.fill: parent; onClicked: ctl.closeDialog() }
    }

    FocusScope {
        id: card
        anchors.centerIn: parent
        width: Math.min(overlay.width - 48, ctl.dialog === "shortcuts" ? 1060 : 680)
        height: Math.min(content.implicitHeight + 56, overlay.height - 32)
        scale: overlay.visible ? 1 : 0.9
        Behavior on scale { SpringAnimation { spring: Theme.springStiffness; damping: Theme.springDamping } }

        Rectangle {
            anchors.fill: parent
            radius: Theme.cornerXL + 8
            color: Theme.surfaceContainerHigh
        }
        MouseArea { anchors.fill: parent }   // swallow clicks

        ColumnLayout {
            id: content
            anchors.fill: parent
            anchors.margins: 28
            spacing: 16

            // ------------------------------------------------ settings
            Flickable {
                visible: ctl.dialog === "settings"
                Layout.fillWidth: true
                Layout.preferredHeight: visible ? Math.min(settingsCol.implicitHeight, overlay.height - 110) : 0
                contentHeight: settingsCol.implicitHeight
                clip: true
                boundsBehavior: Flickable.StopAtBounds
            ColumnLayout {
                id: settingsCol
                width: parent.width
                spacing: 14
                Text { text: "Settings"; font.pixelSize: Theme.displaySmall; font.weight: Theme.weightEmphasized; color: Theme.fgSurface }

                Repeater {
                    model: [
                        { title: "Resume (.docx)", source: "resume" },
                        { title: "References (.docx)", source: "references" }
                    ]
                    delegate: ColumnLayout {
                        id: pathRow
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: 6
                        Text { text: pathRow.modelData.title; font.pixelSize: Theme.labelLarge; font.weight: Theme.weightEmphasized; color: Theme.fgSurfaceVariant }
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8
                            Rectangle {
                                Layout.fillWidth: true
                                height: 48
                                radius: Theme.cornerL
                                color: Theme.surfaceContainerLowest
                                border.width: pathInput.activeFocus ? 2 : 1
                                border.color: pathInput.activeFocus ? Theme.primary : Theme.outline
                                TextInput {
                                    id: pathInput
                                    anchors.fill: parent
                                    anchors.leftMargin: 16; anchors.rightMargin: 16
                                    verticalAlignment: TextInput.AlignVCenter
                                    clip: true
                                    font.pixelSize: Theme.bodyMedium
                                    color: Theme.fgSurface
                                    selectByMouse: true
                                    text: pathRow.modelData.source === "resume" ? ctl.resumePath : ctl.referencesPath
                                    onAccepted: ctl.reextract(pathRow.modelData.source, text)
                                }
                            }
                            Pill { label: "Browse"; onClicked: { picker.source = pathRow.modelData.source; picker.input = pathInput; picker.open() } }
                            Pill { label: "Re-extract"; filled: true; onClicked: ctl.reextract(pathRow.modelData.source, pathInput.text) }
                        }
                    }
                }

                // ---- scroll speed
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 14
                    Text { text: "Scroll speed"; Layout.preferredWidth: 110; font.pixelSize: Theme.labelLarge; font.weight: Theme.weightEmphasized; color: Theme.fgSurfaceVariant }
                    Item {
                        id: slider
                        Layout.fillWidth: true
                        height: 36
                        readonly property real minV: 0.5
                        readonly property real maxV: 5.0
                        readonly property real frac: (ctl.scrollSpeed - minV) / (maxV - minV)
                        function setFrom(x) {
                            var f = Math.max(0, Math.min(1, x / width))
                            ctl.setScrollSpeed(minV + f * (maxV - minV))
                        }
                        Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 8; radius: 4; color: Theme.surfaceContainerHighest }
                        Rectangle { anchors.verticalCenter: parent.verticalCenter; width: slider.frac * parent.width; height: 8; radius: 4; color: Theme.primary }
                        Rectangle {
                            anchors.verticalCenter: parent.verticalCenter
                            x: slider.frac * (parent.width - width)
                            width: sliderMouse.pressed ? 4 : 6; height: 36; radius: 3
                            color: Theme.primary
                        }
                        MouseArea {
                            id: sliderMouse
                            anchors.fill: parent
                            onPressed: (m) => slider.setFrom(m.x)
                            onPositionChanged: (m) => { if (pressed) slider.setFrom(m.x) }
                        }
                    }
                    Text { text: ctl.scrollSpeed.toFixed(1) + "\u00d7"; Layout.preferredWidth: 44; horizontalAlignment: Text.AlignRight; font.pixelSize: Theme.bodyMedium; color: Theme.fgSurface }
                }

                // ---- updating from new documents
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: updateCol.implicitHeight + 28
                    radius: Theme.cornerL
                    color: Theme.secondaryContainer
                    ColumnLayout {
                        id: updateCol
                        anchors.fill: parent
                        anchors.margins: 16
                        spacing: 8
                        Text { text: "Updating from a new resume"; font.pixelSize: Theme.titleMedium; font.weight: Theme.weightEmphasized; color: Theme.fgSecondaryContainer }
                        Text {
                            Layout.fillWidth: true
                            wrapMode: Text.Wrap
                            font.pixelSize: Theme.bodyMedium
                            color: Theme.fgSecondaryContainer
                            text: "Same file edited? Press Re-extract above (or F5).\n" +
                                  "New file, or other details (LinkedIn, salary, a PDF)? Copy the prompt below, open Claude Code " +
                                  "(in the Resume Copier folder, or anywhere once the update-resume skill is installed), paste it, and " +
                                  "fill in the file paths. Claude updates your entries, tells you what changed, and this window " +
                                  "refreshes by itself. Ctrl+Z undoes it. Your own edits are always kept."
                        }
                        RowLayout {
                            spacing: 8
                            Pill { label: "Copy update prompt"; filled: true; onClicked: ctl.copyUpdatePrompt() }
                            Text { text: "Skill: github.com/FarPrince/resume-extract"; font.pixelSize: Theme.labelSmall; color: Theme.fgSecondaryContainer; opacity: 0.8 }
                        }
                    }
                }

                Text {
                    Layout.fillWidth: true
                    visible: ctl.warnings !== ""
                    text: ctl.warnings
                    wrapMode: Text.Wrap
                    font.pixelSize: Theme.bodyMedium
                    color: Theme.fgTertiaryContainer
                }
                Text {
                    Layout.fillWidth: true
                    text: "Your edits and deletions are kept when re-extracting.\nData file: " + ctl.dataPath
                    wrapMode: Text.WrapAnywhere
                    font.pixelSize: Theme.labelSmall
                    color: Theme.fgSurfaceVariant
                }
                RowLayout {
                    Layout.fillWidth: true
                    Item { Layout.fillWidth: true }
                    Pill { label: "Close"; filled: true; onClicked: ctl.closeDialog() }
                }
            }
            }

            // ------------------------------------------------ shortcuts
            ColumnLayout {
                visible: ctl.dialog === "shortcuts"
                Layout.fillWidth: true
                spacing: 12
                Text { text: "Keyboard shortcuts"; font.pixelSize: Theme.displaySmall; font.weight: Theme.weightEmphasized; color: Theme.fgSurface }

                Flickable {
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.min(shortcutGrid.implicitHeight, overlay.height - 230)
                    contentHeight: shortcutGrid.implicitHeight
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    GridLayout {
                        id: shortcutGrid
                        width: parent.width
                        columns: 2
                        columnSpacing: 32
                        rowSpacing: 6
                        flow: GridLayout.TopToBottom
                        rows: 11
                        Repeater {
                            model: [
                                ["Arrow keys", "Move one cell"],
                                ["Ctrl + Arrow", "Previous / next section"],
                                ["Alt + Arrow", "Row start / end, first / last row"],
                                ["Enter", "Search bar: jump to the first cell. Grid: copy the cell"],
                                ["Ctrl+Shift+C  /  Ctrl+C", "Copy the row (tab-separated)  /  the cell"],
                                ["Ctrl+F", "Back to search (focused whenever the window is)"],
                                ["Esc", "Grid: back to search. Search: clear it"],
                                ["F2  /  double-click", "Edit cell (Enter saves, Esc cancels)"],
                                ["Delete", "Clear the cell"],
                                ["Ctrl+R", "Reset to the original resume value"],
                                ["Tab  /  Shift+Tab", "Next / previous cell"],
                                ["Ctrl+N", "Add an entry, or a field in list sections"],
                                ["Ctrl+Shift+A", "Add a field to this entry"],
                                ["Ctrl+Shift+N", "Add section"],
                                ["Ctrl+Shift+Delete", "Delete field"],
                                ["Ctrl+Shift+Backspace", "Delete the entry"],
                                ["Ctrl+Z  /  Ctrl+Y", "Undo / redo"],
                                ["PgUp  /  PgDn", "Move ten rows"],
                                ["F5", "Re-extract resume and references"],
                                ["Ctrl+,", "Settings"],
                                ["F1  /  Ctrl+/", "This sheet"],
                                ["Ctrl+Q", "Quit"]
                            ]
                            delegate: RowLayout {
                                id: sc
                                required property var modelData
                                Layout.fillWidth: true
                                spacing: 14
                                Rectangle {
                                    Layout.preferredWidth: 190
                                    height: 30
                                    radius: 10
                                    color: Theme.surfaceContainerHighest
                                    Text { anchors.centerIn: parent; text: sc.modelData[0]; font.pixelSize: Theme.labelSmall + 1; font.weight: Theme.weightEmphasized; color: Theme.fgSurface }
                                }
                                Text { Layout.fillWidth: true; text: sc.modelData[1]; font.pixelSize: Theme.labelLarge; color: Theme.fgSurfaceVariant; wrapMode: Text.Wrap }
                            }
                        }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    Item { Layout.fillWidth: true }
                    Pill { label: "Close"; filled: true; onClicked: ctl.closeDialog() }
                }
            }

            // ------------------------------------------------ prompt
            ColumnLayout {
                visible: ctl.dialog === "prompt"
                Layout.fillWidth: true
                spacing: 16
                Text { text: ctl.promptTitle; font.pixelSize: Theme.displaySmall; font.weight: Theme.weightEmphasized; color: Theme.fgSurface }
                Rectangle {
                    Layout.fillWidth: true
                    height: 52
                    radius: Theme.cornerL
                    color: Theme.surfaceContainerLowest
                    border.width: 2
                    border.color: Theme.primary
                    TextInput {
                        id: promptInput
                        anchors.fill: parent
                        anchors.leftMargin: 18; anchors.rightMargin: 18
                        verticalAlignment: TextInput.AlignVCenter
                        font.pixelSize: Theme.titleMedium
                        color: Theme.fgSurface
                        selectByMouse: true
                        onAccepted: ctl.acceptPrompt(text, toggle.checked)
                        Text {
                            visible: promptInput.text === ""
                            anchors.verticalCenter: parent.verticalCenter
                            text: ctl.promptLabel
                            font: promptInput.font
                            color: Theme.outline
                        }
                        Connections {
                            target: ctl
                            function onPromptChanged() { promptInput.text = ""; toggle.checked = true; promptInput.forceActiveFocus() }
                            function onDialogChanged() { if (ctl.dialog === "prompt") promptInput.forceActiveFocus() }
                        }
                    }
                }
                RowLayout {
                    visible: ctl.promptToggle !== ""
                    spacing: 12
                    Rectangle {
                        id: toggle
                        property bool checked: true
                        width: 52; height: 32; radius: 16
                        color: checked ? Theme.primary : Theme.surfaceContainerHighest
                        border.width: checked ? 0 : 2
                        border.color: Theme.outline
                        Behavior on color { ColorAnimation { duration: 120 } }
                        Rectangle {
                            width: toggle.checked ? 24 : 16; height: width; radius: width / 2
                            anchors.verticalCenter: parent.verticalCenter
                            x: toggle.checked ? parent.width - width - 4 : 8
                            color: toggle.checked ? Theme.fgPrimary : Theme.outline
                            Behavior on x { SpringAnimation { spring: Theme.springStiffness; damping: Theme.springDamping } }
                            Behavior on width { SpringAnimation { spring: Theme.springStiffness; damping: Theme.springDamping } }
                        }
                        MouseArea { anchors.fill: parent; onClicked: toggle.checked = !toggle.checked }
                    }
                    Text { text: ctl.promptToggle; font.pixelSize: Theme.bodyMedium; color: Theme.fgSurface }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Item { Layout.fillWidth: true }
                    Pill { label: "Cancel"; onClicked: ctl.closeDialog() }
                    Pill { label: "Add"; filled: true; onClicked: ctl.acceptPrompt(promptInput.text, toggle.checked) }
                }
            }
        }
    }

    FileDialog {
        id: picker
        property string source: "resume"
        property var input: null
        title: "Choose a .docx file"
        nameFilters: ["Word documents (*.docx)"]
        onAccepted: {
            if (input) {
                var p = selectedFile.toString().replace(/^file:\/\//, "")
                input.text = decodeURIComponent(p)
            }
        }
    }
}
