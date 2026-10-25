import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import QtQuick.Controls.Basic as Basic
import QtQuick.Shapes
import "."

Window {
    id: win
    width: 1320
    height: 820
    minimumWidth: 760
    minimumHeight: 480
    visible: true
    title: "Resume Copier"
    color: Theme.surface

    // Keyboard focus lives in the search bar ("search" mode) or the grid ("grid" mode).
    // Gaining window focus always returns it to the search bar.
    function applyFocus(selectAll) {
        if (ctl.dialog !== "" || ctl.editing) return
        if (ctl.mode === "grid") {
            gridKeys.forceActiveFocus()
        } else {
            search.forceActiveFocus()
            if (selectAll) search.selectAll()
        }
    }
    onActiveChanged: if (active) ctl.windowActivated()
    Component.onCompleted: applyFocus(false)

    function ensureVisible() {
        if (ctl.curRow < 0) return
        wheel.stopAnimation()
        var reveal = ctl.revealIndex()
        if (reveal < ctl.curRow) list.positionViewAtIndex(reveal, ListView.Contain)
        list.positionViewAtIndex(ctl.curRow, ListView.Contain)
    }

    Connections {
        target: ctl
        function onFocusRequested(selectAll) { win.applyFocus(selectAll) }
        function onModeChanged() { win.applyFocus(false) }
        function onTypeIntoSearch(t) { search.insert(search.length, t); search.cursorPosition = search.length }
        function onScrollToCursor() { Qt.callLater(win.ensureVisible) }
        function onSearchTextChanged() { if (search.text !== ctl.searchText) search.text = ctl.searchText }
        function onToastChanged() { snackbar.show(ctl.toastText) }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // ---------------------------------------------------------------- top bar
        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 24
            Layout.rightMargin: 24
            Layout.topMargin: 20
            Layout.bottomMargin: 4
            spacing: 16

            Text {
                text: "Resume Copier"
                font.pixelSize: Theme.displaySmall
                font.weight: Theme.weightEmphasized
                color: Theme.fgSurface
            }

            Rectangle {
                id: searchBar
                Layout.fillWidth: true
                Layout.preferredHeight: 56
                radius: 28
                color: Theme.surfaceContainerHigh
                border.width: win.active && ctl.mode === "search" ? 2 : 0
                border.color: Theme.primary

                Shape {
                    id: magnifier
                    x: 20; y: 16; width: 24; height: 24
                    ShapePath {
                        strokeColor: Theme.fgSurfaceVariant
                        strokeWidth: 2.4
                        fillColor: "transparent"
                        capStyle: ShapePath.RoundCap
                        PathAngleArc { centerX: 10; centerY: 10; radiusX: 7; radiusY: 7; startAngle: 0; sweepAngle: 360 }
                    }
                    ShapePath {
                        strokeColor: Theme.fgSurfaceVariant
                        strokeWidth: 2.4
                        capStyle: ShapePath.RoundCap
                        startX: 15.5; startY: 15.5
                        PathLine { x: 21; y: 21 }
                    }
                }

                TextInput {
                    id: search
                    anchors.left: parent.left
                    anchors.right: clearButton.left
                    anchors.leftMargin: 56
                    anchors.rightMargin: 8
                    anchors.verticalCenter: parent.verticalCenter
                    font.pixelSize: Theme.titleMedium
                    color: Theme.fgSurface
                    selectionColor: Theme.primaryContainer
                    selectedTextColor: Theme.fgPrimaryContainer
                    selectByMouse: true
                    clip: true

                    Text {
                        visible: search.text === ""
                        anchors.verticalCenter: parent.verticalCenter
                        text: "Search fields, then press Enter to jump to the results"
                        font: search.font
                        color: Theme.fgSurfaceVariant
                    }

                    onTextChanged: ctl.setSearch(text)
                    onActiveFocusChanged: if (activeFocus) ctl.setMode("search")
                    Keys.priority: Keys.BeforeItem
                    Keys.onPressed: (e) => {
                        e.accepted = ctl.handleKey(e.key, e.modifiers, e.text, search.selectedText.length > 0)
                    }
                }

                Rectangle {
                    id: clearButton
                    anchors.right: parent.right
                    anchors.rightMargin: 10
                    anchors.verticalCenter: parent.verticalCenter
                    width: 36; height: 36; radius: 18
                    color: clearMouse.containsMouse ? Theme.surfaceContainerHighest : "transparent"
                    visible: search.text !== ""
                    Shape {
                        anchors.centerIn: parent
                        width: 14; height: 14
                        ShapePath {
                            strokeColor: Theme.fgSurfaceVariant
                            strokeWidth: 2.2
                            capStyle: ShapePath.RoundCap
                            PathMove { x: 1; y: 1 }
                            PathLine { x: 13; y: 13 }
                            PathMove { x: 13; y: 1 }
                            PathLine { x: 1; y: 13 }
                        }
                    }
                    MouseArea {
                        id: clearMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: { ctl.setSearch(""); ctl.setMode("search"); win.applyFocus(false) }
                    }
                }
            }

            Pill { label: "Shortcuts"; hint: "F1"; onClicked: ctl.openDialog("shortcuts") }
            Pill { label: "Settings"; hint: "Ctrl+,"; onClicked: ctl.openDialog("settings") }
        }

        // ---------------------------------------------------------------- sheet
        ListView {
            id: list
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            model: ctl.model
            interactive: false            // desktop behavior: wheel, scrollbar and keys only; no drag-to-scroll
            boundsBehavior: Flickable.StopAtBounds
            cacheBuffer: 4000
            reuseItems: false
            delegate: SheetRow {}

            // number of cells per row, from the available width
            readonly property int cols: Math.max(1, Math.min(6, Math.floor((width - 48) / 300)))
            onColsChanged: colsTimer.restart()
            Timer { id: colsTimer; interval: 60; onTriggered: ctl.setColumns(list.cols) }
            Component.onCompleted: ctl.setColumns(cols)

            property real savedY: 0
            Connections {
                target: ctl.model
                function onModelAboutToBeReset() { list.savedY = list.contentY }
                function onModelReset() { Qt.callLater(function () { list.contentY = list.savedY; win.ensureVisible() }) }
            }

            // Wheel scrolling: notch size follows the desktop's "scroll lines" setting times the
            // user's speed factor (Settings). Touchpads scroll with the finger and coast after
            // lift-off; wheel notches get a short ease.
            WheelHandler {
                id: wheel
                target: null
                orientation: Qt.Vertical
                acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
                property real velocity: 0          // px/s of content motion, from recent touchpad events
                property real lastTime: 0
                property bool touching: false
                function stopAnimation() { scrollAnim.stop(); flingAnim.stop() }
                function clampY(y) {
                    return Math.max(list.originY, Math.min(list.originY + list.contentHeight - list.height, y))
                }
                onWheel: (e) => {
                    var speed = ctl.scrollSpeed
                    if (e.pixelDelta.y !== 0) {
                        stopAnimation()
                        var dy = e.pixelDelta.y * speed
                        list.contentY = clampY(list.contentY - dy)
                        var now = Date.now()
                        var gap = lastTime > 0 ? now - lastTime : 1000
                        var inst = -dy / Math.max(0.004, gap / 1000)
                        velocity = gap < 100 ? velocity * 0.5 + inst * 0.5 : 0
                        lastTime = now
                        touching = true
                        endTimer.restart()
                    } else if (e.angleDelta.y !== 0) {
                        var lines = Qt.styleHints.wheelScrollLines > 0 ? Qt.styleHints.wheelScrollLines : 3
                        var base = scrollAnim.running ? scrollAnim.to : list.contentY
                        stopAnimation()
                        scrollAnim.from = list.contentY
                        scrollAnim.to = clampY(base - e.angleDelta.y / 120 * lines * 20 * speed)
                        scrollAnim.start()
                    }
                }
                // No wheel event for a moment after a touchpad swipe means the fingers lifted: coast.
                function finishTouch() {
                    if (!touching) return
                    touching = false
                    var v = Math.max(-6000, Math.min(6000, velocity))
                    velocity = 0
                    if (Math.abs(v) < 120) return
                    var decel = 2200                          // px/s^2
                    var duration = Math.abs(v) / decel
                    flingAnim.from = list.contentY
                    flingAnim.to = clampY(list.contentY + v * duration / 2)
                    flingAnim.duration = Math.max(60, duration * 1000)
                    flingAnim.start()
                }
            }
            Timer { id: endTimer; interval: 70; onTriggered: wheel.finishTouch() }
            NumberAnimation { id: scrollAnim; target: list; property: "contentY"; duration: 120; easing.type: Easing.OutCubic }
            NumberAnimation { id: flingAnim; target: list; property: "contentY"; easing.type: Easing.OutQuad }

            Basic.ScrollBar.vertical: Basic.ScrollBar {
                policy: Basic.ScrollBar.AsNeeded
                contentItem: Rectangle { implicitWidth: 8; radius: 4; color: Theme.outline; opacity: parent.active ? 0.8 : 0.4 }
            }

            Text {
                visible: list.count === 0
                anchors.centerIn: parent
                text: "No matches"
                font.pixelSize: Theme.headlineSmall
                color: Theme.fgSurfaceVariant
            }
        }

        // ---------------------------------------------------------------- status bar
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 44
            color: Theme.surfaceContainer
            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 24
                anchors.rightMargin: 24
                spacing: 16
                Text {
                    Layout.fillWidth: true
                    text: ctl.statusText
                    elide: Text.ElideRight
                    font.pixelSize: Theme.labelLarge
                    font.weight: Theme.weightMedium
                    color: Theme.fgSurface
                }
                Repeater {
                    model: [["Enter", ctl.mode === "grid" ? "copy" : "open results"], ["F2", "edit"], ["Ctrl+F", "search"], ["F1", "all shortcuts"]]
                    delegate: Row {
                        id: hintRow
                        required property var modelData
                        spacing: 6
                        Rectangle {
                            height: 22; width: keyText.implicitWidth + 14; radius: 7
                            color: Theme.surfaceContainerHighest
                            anchors.verticalCenter: parent.verticalCenter
                            Text { id: keyText; anchors.centerIn: parent; text: hintRow.modelData[0]; font.pixelSize: Theme.labelSmall; font.weight: Theme.weightEmphasized; color: Theme.fgSurface }
                        }
                        Text { text: hintRow.modelData[1]; font.pixelSize: Theme.labelSmall; color: Theme.fgSurfaceVariant; anchors.verticalCenter: parent.verticalCenter }
                    }
                }
            }
        }
    }

    // Holds keyboard focus in "grid" mode and feeds keys to the controller.
    Item {
        id: gridKeys
        onActiveFocusChanged: if (activeFocus) ctl.setMode("grid")
        Keys.priority: Keys.BeforeItem
        Keys.onPressed: (e) => { e.accepted = ctl.handleKey(e.key, e.modifiers, e.text, false) }
    }

    // ---------------------------------------------------------------- snackbar
    Rectangle {
        id: snackbar
        property string message: ""
        function show(text) { message = text; opacity = 1; yOffset = 0; hideTimer.restart() }
        property real yOffset: 20
        anchors.horizontalCenter: parent.horizontalCenter
        y: parent.height - 44 - height - 20 + yOffset
        height: 48
        width: snackText.implicitWidth + 48
        radius: 16
        color: Theme.inverseSurface
        opacity: 0
        visible: opacity > 0.01
        Behavior on opacity { NumberAnimation { duration: 140 } }
        Behavior on yOffset { SpringAnimation { spring: Theme.springStiffness; damping: Theme.springDamping } }
        Text {
            id: snackText
            anchors.centerIn: parent
            text: snackbar.message
            font.pixelSize: Theme.bodyMedium
            font.weight: Theme.weightMedium
            color: Theme.inverseOnSurface
        }
        Timer { id: hideTimer; interval: 1700; onTriggered: { snackbar.opacity = 0; snackbar.yOffset = 20 } }
    }

    Dialogs { anchors.fill: parent }
}
