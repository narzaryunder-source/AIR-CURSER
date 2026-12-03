import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Item {
    id: root
    focus: true
    property bool locked: shell.locked
    property bool dark: shell.dark
    property bool materialEffects: shell.motion
    property string glassStyle: shell.glassStyle
    property string scene: shell.scene
    property color ink: dark ? "#f4f7fa" : "#1a2836"
    property color sub: dark ? "#c1d0d7" : "#495969"
    property color selection: dark ? "#405e75" : "#a8cbea"
    property string overlay: ""
    onOverlayChanged: shell.cover(overlay)
    property string notice: ""
    property int dockSize: Math.min(51, Math.max(32, Math.floor((width - 115) / Math.max(9, shell.dock.length))))
    property string family: Qt.platform.os === "windows" ? "Segoe UI Variable" : "DejaVu Sans"
    function showOverlay(name) {
        overlay = overlay === name ? "" : name;
        if (overlay === "spotlight" || overlay === "launcher")
            shell.search("");
        if (overlay === "overview")
            shell.capture();
        if (!overlay)
            root.forceActiveFocus();
    }
    function run(command) {
        overlay = "";
        shell.action(command);
    }
    Connections {
        target: shell
        function onOverlayRequested(name) {
            root.showOverlay(name);
        }
        function onFeedback(message) {
            root.notice = message;
            noticeTimer.restart();
        }
        function onLockedChanged() {
            root.overlay = "";
            root.notice = "";
        }
    }
    Keys.onEscapePressed: {
        if (overlay) {
            overlay = "";
            root.forceActiveFocus();
        } else
            shell.action("exit-full");
    }
    Image {
        anchors.fill: parent
        source: shell.wallpaperUrl
        sourceSize.width: shell.wallpaperWidth
        fillMode: Image.PreserveAspectCrop
        asynchronous: false
    }
    Rectangle {
        anchors.fill: parent
        color: "#26385d"
        opacity: shell.dusk
    }
    Rectangle {
        anchors.fill: parent
        color: root.dark ? "#21102032" : "#04091418"
    }
    Rectangle {
        anchors.fill: parent
        visible: root.locked
        gradient: Gradient {
            GradientStop {
                position: 0
                color: "#230f1c2b"
            }
            GradientStop {
                position: .45
                color: "transparent"
            }
            GradientStop {
                position: 1
                color: "#7e0c1720"
            }
        }
    }
    component WhiteText: Text {
        color: "white"
        font.family: root.family
        renderType: Text.QtRendering
        style: Text.Raised
        styleColor: "#45081927"
    }
    component Info: Text {
        color: root.ink
        font.family: root.family
        elide: Text.ElideRight
        verticalAlignment: Text.AlignVCenter
    }
    component Hit: MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
    }
    component MenuItem: Item {
        property string text: ""
        property string glyph: ""
        property string command: ""
        property bool bold: false
        width: glyph ? 32 : caption.implicitWidth + 16
        height: 30
        Rectangle {
            anchors.fill: parent
            anchors.margins: 2
            radius: 6
            color: hit.containsMouse ? "#42ffffff" : "transparent"
        }
        WhiteText {
            id: caption
            anchors.centerIn: parent
            text: parent.text
            font.pixelSize: 13
            font.weight: parent.bold ? Font.DemiBold : Font.Normal
        }
        Glyph {
            anchors.centerIn: parent
            width: 17
            height: 17
            symbol: parent.glyph
            visible: parent.glyph !== ""
        }
        Hit {
            id: hit
            onClicked: {
                if (["spotlight", "quick", "notifications", "overview"].includes(command))
                    root.showOverlay(command);
                else if (command.startsWith("menu:")) {
                    let p = mapToItem(root, 0, height);
                    shell.menu(command.slice(5), p.x, p.y);
                } else
                    root.run(command);
            }
        }
        Accessible.role: Accessible.Button
        Accessible.name: text || command
    }

    Item {
        anchors.fill: parent
        visible: !root.locked
        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            onClicked: e => {
                root.overlay = "";
                if (e.button === Qt.RightButton)
                    shell.menu("Desktop", e.x, e.y);
            }
        }
        Rectangle {
            id: menubar
            anchors.top: parent.top
            width: parent.width
            height: 30
            gradient: Gradient {
                GradientStop {
                    position: 0
                    color: "#16091720"
                }
                GradientStop {
                    position: 1
                    color: "transparent"
                }
            }
            Row {
                anchors.left: parent.left
                anchors.leftMargin: 14
                height: 30
                Item {
                    width: 29
                    height: 30
                    Image {
                        anchors.centerIn: parent
                        width: 18
                        height: 18
                        source: shell.assets + "logo96.png"
                    }
                    Hit {
                        onClicked: shell.menu("AirCursor", 14, 30)
                    }
                }
                MenuItem {
                    text: "AirCursor"
                    bold: true
                    command: "menu:AirCursor"
                }
                MenuItem {
                    text: "File"
                    command: "menu:File"
                }
                MenuItem {
                    text: "View"
                    command: "menu:View"
                }
                MenuItem {
                    text: "Window"
                    command: "menu:Window"
                }
            }
            Row {
                anchors.right: parent.right
                anchors.rightMargin: 11
                height: 30
                MenuItem {
                    text: "Return to Windows"
                    command: "switch-windows"
                }
                MenuItem {
                    glyph: "battery"
                    visible: shell.battery !== ""
                    command: "quick"
                }
                MenuItem {
                    glyph: "wireless"
                    command: "quick"
                }
                MenuItem {
                    glyph: "search"
                    command: "spotlight"
                }
                MenuItem {
                    glyph: "control"
                    command: "quick"
                }
                MenuItem {
                    text: shell.clockLine
                    command: "notifications"
                }
            }
        }

        Loader {
            id: calendarLoader
            active: shell.calendarVisible && !root.locked
            anchors.left: parent.left
            anchors.leftMargin: 22
            y: 54
            sourceComponent: CalendarWidget { desktop: root }
        }

        Column {
            id: shortcuts
            anchors.right: parent.right
            anchors.rightMargin: 17
            y: 49
            spacing: 6
            Repeater {
                model: shell.items
                delegate: Item {
                    id: shortcut
                    required property var modelData
                    required property int index
                    width: 94
                    height: 85
                    Image {
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: 2
                        width: 49
                        height: 46
                        source: modelData.art
                    }
                    WhiteText {
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: 51
                        width: 92
                        text: modelData.label
                        horizontalAlignment: Text.AlignHCenter
                        font.pixelSize: 12
                        font.weight: Font.DemiBold
                        elide: Text.ElideMiddle
                    }
                    MouseArea {
                        id: shortHit
                        anchors.fill: parent
                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                        drag.target: dragIcon
                        drag.axis: Drag.YAxis
                        onDoubleClicked: root.run(modelData.target)
                        onClicked: e => {
                            if (e.button === Qt.RightButton) {
                                let p = mapToItem(root, e.x, e.y);
                                shell.menu("shortcut:" + index, p.x, p.y);
                            }
                        }
                        onReleased: {
                            if (Math.abs(dragIcon.y) > 28)
                                shell.reorder(index, Math.round(index + dragIcon.y / 91));
                            dragIcon.y = 0;
                        }
                    }
                    Item {
                        id: dragIcon
                        width: 1
                        height: 1
                    }
                    transform: Translate {
                        y: dragIcon.y
                    }
                }
            }
        }

        Item {
            id: dock
            objectName: "workspaceDock"
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 13
            property real mouseX: dockHover.point.position.x
            property bool active: dockHover.hovered && root.overlay === ""
            width: dockRow.width + 22
            height: root.dockSize + 17
            Glass {
                anchors.fill: parent
                desktop: root
                density: root.dark ? 83 : 77
                corner: 22
                dark: root.dark
            }
            HoverHandler {
                id: dockHover
            }
            Row {
                id: dockRow
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 5
                spacing: 5
                Repeater {
                    model: shell.dock
                    delegate: Item {
                        id: slot
                        required property var modelData
                        required property int index
                        property real near: dock.active ? Math.max(0, 1 - Math.abs(dock.mouseX - (11 + x + width / 2)) / (root.dockSize * 1.75)) : 0
                        property real grow: shell.motion ? near * 18 : 0
                        Behavior on grow {
                            SpringAnimation {
                                spring: 3.0
                                damping: .52
                                epsilon: .2
                            }
                        }
                        width: root.dockSize + (modelData.separator ? 8 : 0)
                        z: near
                        height: root.dockSize + 8
                        Rectangle {
                            visible: modelData.separator
                            width: 1
                            height: root.dockSize * .65
                            anchors.left: parent.left
                            anchors.verticalCenter: parent.verticalCenter
                            color: "#72eaf4ff"
                        }
                        Image {
                            id: art
                            anchors.bottom: parent.bottom
                            anchors.bottomMargin: 4
                            anchors.horizontalCenter: parent.horizontalCenter
                            anchors.horizontalCenterOffset: modelData.separator ? 4 : 0
                            width: root.dockSize
                            height: width
                            transform: Scale {
                                origin.x: art.width / 2
                                origin.y: art.height
                                xScale: (art.width + slot.grow) / art.width
                                yScale: xScale
                            }
                            source: modelData.art
                            sourceSize: Qt.size(155, 155)
                            smooth: true
                        }
                        Rectangle {
                            anchors.horizontalCenter: art.horizontalCenter
                            anchors.bottom: parent.bottom
                            width: 4
                            height: 4
                            radius: 2
                            color: "#ecf6ff"
                            visible: modelData.running
                        }
                        Rectangle {
                            visible: hover.hovered
                            anchors.horizontalCenter: art.horizontalCenter
                            anchors.bottom: art.top
                            anchors.bottomMargin: 9 + slot.grow
                            width: tip.implicitWidth + 20
                            height: 28
                            radius: 9
                            color: "#eb24323d"
                            border.color: "#68dce9f0"
                            z: 3
                            Text {
                                id: tip
                                anchors.centerIn: parent
                                text: modelData.label
                                color: "white"
                                font.family: root.family
                                font.pixelSize: 12
                            }
                        }
                        HoverHandler {
                            id: hover
                        }
                        TapHandler {
                            acceptedButtons: Qt.LeftButton
                            onTapped: {
                                if (modelData.target === "Launcher")
                                    root.showOverlay("spotlight");
                                else if (modelData.target === "Overview")
                                    root.showOverlay("overview");
                                else if (modelData.target === "Control Center")
                                    root.showOverlay("quick");
                                else
                                    root.run(modelData.target);
                            }
                        }
                        TapHandler {
                            acceptedButtons: Qt.RightButton
                            onTapped: {
                                let p = slot.mapToItem(root, 0, 0);
                                shell.menu("dock:" + modelData.target, p.x, p.y);
                            }
                        }
                        Accessible.role: Accessible.Button
                        Accessible.name: modelData.label
                    }
                }
            }
        }

        MouseArea {
            anchors.fill: parent
            visible: root.overlay !== ""
            onClicked: {
                root.overlay = "";
                root.forceActiveFocus();
            }
        }
        Loader {
            id: searchLoader
            objectName: "searchLoader"
            active: root.overlay === "spotlight"
            focus: active
            anchors.horizontalCenter: parent.horizontalCenter
            y: Math.max(48, root.height * .18)
            width: Math.min(652, root.width - 40)
            sourceComponent: Item {
                id: search
                Component.onCompleted: query.forceActiveFocus()
                property bool expanded: false
                readonly property bool showResults: expanded || query.text.trim().length > 0
                implicitHeight: showResults ? Math.min(465, root.height - searchLoader.y - 26) : 75
                Glass {
                    anchors.fill: parent
                    desktop: root
                    corner: 22
                    density: root.dark ? 186 : 195
                }
                MouseArea {
                    anchors.fill: parent
                }
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 15
                    spacing: 7
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 45
                        spacing: 11
                        Glyph {
                            width: 24
                            height: 24
                            symbol: "search"
                            ink: root.sub
                        }
                        TextField {
                            id: query
                            Layout.fillWidth: true
                            font.family: root.family
                            font.pixelSize: 23
                            color: root.ink
                            placeholderText: "Search AirCursor"
                            placeholderTextColor: root.sub
                            background: null
                            onTextChanged: shell.search(text)
                            Keys.onDownPressed: {
                                if (!search.showResults) search.expanded = true;
                                else results.currentIndex = Math.min(results.count - 1, results.currentIndex + 1);
                            }
                            Keys.onUpPressed: results.currentIndex = Math.max(0, results.currentIndex - 1)
                            onAccepted: {
                                if (search.showResults && results.currentIndex >= 0)
                                    root.run(shell.results[results.currentIndex].target);
                            }
                        }
                        Info {
                            text: search.showResults ? "esc" : "↓   Browse"
                            color: root.sub
                            font.pixelSize: 11
                        }
                    }
                    Rectangle {
                        visible: search.showResults
                        Layout.fillWidth: true
                        height: 1
                        color: root.dark ? "#4098a8b7" : "#308297a5"
                    }
                    ListView {
                        id: results
                        visible: search.showResults
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        model: shell.results
                        section.property: "group"
                        section.delegate: Info {
                            required property string section
                            width: results.width
                            height: 21
                            text: section
                            color: root.sub
                            font.weight: Font.DemiBold
                            font.pixelSize: 11
                            leftPadding: 9
                        }
                        currentIndex: 0
                        spacing: 2
                        delegate: Rectangle {
                            required property var modelData
                            required property int index
                            width: results.width
                            height: 41
                            radius: 8
                            color: ListView.isCurrentItem ? root.selection : "transparent"
                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 10
                                anchors.rightMargin: 12
                                spacing: 10
                                Image {
                                    source: modelData.art
                                    Layout.preferredWidth: 30
                                    Layout.preferredHeight: 30
                                }
                                Info {
                                    text: modelData.label
                                    Layout.fillWidth: true
                                    font.pixelSize: 14
                                }
                                Info {
                                    text: modelData.kind
                                    color: root.sub
                                    font.pixelSize: 11
                                }
                            }
                            Hit {
                                acceptedButtons: Qt.LeftButton | Qt.RightButton
                                onClicked: e => {
                                    if (e.button === Qt.RightButton) {
                                        shell.pinResult(modelData.target);
                                    } else {
                                        results.currentIndex = index;
                                        root.run(modelData.target);
                                    }
                                }
                            }
                        }
                    }
                    RowLayout {
                        visible: search.showResults
                        Layout.fillWidth: true
                        Info {
                            text: "↑ ↓   Select"
                            color: root.sub
                            font.pixelSize: 11
                        }
                        Item {
                            Layout.fillWidth: true
                        }
                        Info {
                            text: "↵   Open"
                            color: root.sub
                            font.pixelSize: 11
                        }
                    }
                }
            }
        }

        Loader {
            id: launcherLoader
            objectName: "launcherLoader"
            active: root.overlay === "launcher"
            focus: active
            anchors.horizontalCenter: parent.horizontalCenter
            y: Math.max(46, root.height * .15)
            width: Math.min(720, root.width - 36)
            height: Math.min(490, root.height - y - 40)
            sourceComponent: Item {
                id: launcher
                Component.onCompleted: appQuery.forceActiveFocus()
                Glass {
                    anchors.fill: parent
                    desktop: root
                    corner: 26
                    density: root.dark ? 202 : 210
                }
                MouseArea { anchors.fill: parent }
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 22
                    spacing: 12
                    RowLayout {
                        spacing: 12
                        Glyph { width: 23; height: 23; symbol: "search"; ink: root.sub }
                        TextField {
                            id: appQuery
                            Layout.fillWidth: true
                            font.family: root.family
                            font.pixelSize: 21
                            color: root.ink
                            placeholderText: "Search applications"
                            placeholderTextColor: root.sub
                            background: null
                            onTextChanged: shell.search(text)
                            onAccepted: { if (apps.currentItem) root.run(apps.currentItem.modelData.target); }
                            Keys.onDownPressed: { apps.forceActiveFocus(); }
                        }
                    }
                    GridView {
                        id: apps
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        keyNavigationEnabled: true
                        cellWidth: width / Math.max(1, Math.floor(width / 105))
                        cellHeight: 92
                        model: launcher.visible ? shell.results : []
                        currentIndex: 0
                        Keys.onReturnPressed: { if (currentItem) root.run(currentItem.modelData.target); }
                        delegate: Item {
                            required property var modelData
                            required property int index
                            width: apps.cellWidth
                            height: apps.cellHeight
                            Rectangle {
                                anchors.fill: parent
                                anchors.margins: 3
                                radius: 13
                                color: appHit.containsMouse || (apps.activeFocus && parent.GridView.isCurrentItem) ? root.selection : "transparent"
                            }
                            Image {
                                anchors.horizontalCenter: parent.horizontalCenter
                                y: 7
                                width: 44
                                height: 44
                                fillMode: Image.PreserveAspectFit
                                source: modelData.art
                            }
                            Info {
                                x: 3
                                y: 56
                                width: parent.width - 6
                                text: modelData.label
                                maximumLineCount: 2
                                wrapMode: Text.Wrap
                                horizontalAlignment: Text.AlignHCenter
                                font.pixelSize: 12
                            }
                            Hit {
                                id: appHit
                                onClicked: root.run(modelData.target)
                            }
                            Accessible.role: Accessible.Button
                            Accessible.name: modelData.label
                        }
                        Info {
                            anchors.centerIn: parent
                            visible: parent.count === 0
                            text: "No matching applications"
                        }
                    }
                }
            }
        }

        Loader {
            id: quickLoader
            objectName: "quickLoader"
            active: root.overlay === "quick" || root.overlay === "notifications"
            focus: active
            width: Math.min(344, root.width - 26)
            height: root.overlay === "quick" ? 320 : 268
            anchors.right: parent.right
            anchors.rightMargin: 12
            y: 38
            sourceComponent: Item {
                id: quick
                Glass {
                    visible: root.overlay === "notifications"
                    anchors.fill: parent
                    desktop: root
                    density: root.dark ? 155 : 167
                    corner: 24
                }
                MouseArea {
                    anchors.fill: parent
                }
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 18
                    spacing: 10
                    Info {
                        visible: root.overlay === "notifications"
                        text: "Notifications"
                        font.pixelSize: 19
                        font.weight: Font.DemiBold
                    }
                    GridLayout {
                        visible: root.overlay === "quick"
                        columns: 2
                        columnSpacing: 8
                        rowSpacing: 8
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Repeater {
                            model: [["wireless", "Hotspot", shell.network, "hotspot"], ["phone", "Phone input", shell.receiver, "remote"], ["sun", "Appearance", root.dark ? "Dark" : "Light", "toggle-appearance"], ["grid", "Workspace", shell.spaceName, "next-space"], ["display", "Display", "Windows settings", "settings:display"], ["sound", "Sound", "Windows settings", "settings:sound"]]
                            delegate: Rectangle {
                                required property var modelData
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Layout.preferredWidth: 135
                                radius: 23
                                color: "transparent"
                                Glass {
                                    anchors.fill: parent
                                    desktop: root
                                    corner: 23
                                    density: b.containsMouse ? 211 : 161
                                }
                                Row {
                                    anchors.left: parent.left
                                    anchors.leftMargin: 9
                                    anchors.verticalCenter: parent.verticalCenter
                                    spacing: 7
                                    Rectangle {
                                        width: 31
                                        height: 31
                                        radius: 16
                                        color: root.dark ? "#494e6476" : "#aaddebfa"
                                        Glyph {
                                            anchors.centerIn: parent
                                            width: 18
                                            height: 18
                                            symbol: modelData[0]
                                            ink: root.ink
                                        }
                                    }
                                    Column {
                                        anchors.verticalCenter: parent.verticalCenter
                                        spacing: 2
                                        Info {
                                            text: modelData[1]
                                            font.weight: Font.DemiBold
                                            font.pixelSize: 13
                                        }
                                        Info {
                                            text: modelData[2]
                                            width: 91
                                            font.pixelSize: 10
                                            color: root.sub
                                        }
                                    }
                                }
                                Hit {
                                    id: b
                                    onClicked: root.run(modelData[3])
                                }
                            }
                        }
                    }
                    ListView {
                        visible: root.overlay === "notifications"
                        Layout.fillHeight: true
                        Layout.fillWidth: true
                        clip: true
                        model: shell.notes
                        delegate: Info {
                            required property string modelData
                            text: modelData
                            width: ListView.view.width
                            wrapMode: Text.WordWrap
                            font.pixelSize: 13
                            topPadding: 6
                            bottomPadding: 6
                        }
                        Info {
                            visible: parent.count === 0
                            anchors.centerIn: parent
                            text: "No new notifications"
                            color: root.sub
                            font.pixelSize: 13
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        Info {
                            text: root.overlay === "quick" ? shell.profileName : "AirCursor"
                            style: root.overlay === "quick" ? Text.Raised : Text.Normal
                            styleColor: "#6c0c2436"
                            font.pixelSize: 12
                            color: root.overlay === "quick" ? "white" : root.sub
                            Layout.fillWidth: true
                        }
                        Button {
                            text: root.overlay === "quick" ? "Open Settings  ›" : "Done"
                            id: quickDone
                            palette.buttonText: root.ink
                            horizontalPadding: 14
                            background: Rectangle {
                                radius: height / 2
                                color: root.dark ? "#ec344756" : "#e6edf4f8"
                                border.width: 1
                                border.color: quickDone.hovered ? root.selection : "#6cffffff"
                            }
                            onClicked: root.overlay === "quick" ? root.run("Settings") : root.overlay = ""
                        }
                    }
                }
            }
        }

        Loader {
            id: overviewLoader
            objectName: "overviewLoader"
            active: root.overlay === "overview"
            focus: active
            anchors.fill: parent
            sourceComponent: Rectangle {
                color: "#b71b2935"
                ColumnLayout {
                        anchors.margins: 34
                    spacing: 20
                    RowLayout {
                        Layout.fillWidth: true
                        WhiteText {
                            text: "Window overview"
                            font.pixelSize: 24
                        }
                        Item {
                            Layout.fillWidth: true
                        }
                        Button {
                            text: "Workspace 1"
                            onClicked: root.run("space:1")
                        }
                        Button {
                            text: "Workspace 2"
                            onClicked: root.run("space:2")
                        }
                        Button {
                            text: "Done"
                            onClicked: root.overlay = ""
                        }
                    }
                    GridView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        model: shell.windows
                        cellWidth: Math.min(330, width / 2)
                        cellHeight: 220
                        delegate: Item {
                            required property var modelData
                            width: GridView.view.cellWidth - 16
                            height: 202
                            Image {
                                                anchors.bottomMargin: 29
                                source: modelData.preview
                                fillMode: Image.PreserveAspectFit
                                cache: false
                            }
                            WhiteText {
                                anchors.horizontalCenter: parent.horizontalCenter
                                anchors.bottom: parent.bottom
                                text: modelData.label
                                font.pixelSize: 13
                            }
                            Hit {
                                onClicked: root.run(modelData.target)
                            }
                        }
                        WhiteText {
                            anchors.centerIn: parent
                            visible: parent.count === 0
                            text: "No open windows"
                            font.pixelSize: 16
                        }
                    }
                }
            }
        }
    }

    Item {
        anchors.fill: parent
        visible: root.locked
        Column {
            anchors.horizontalCenter: parent.horizontalCenter
            y: Math.max(26, parent.height * .12)
            spacing: 0
            WhiteText {
                anchors.horizontalCenter: parent.horizontalCenter
                text: shell.dateLine
                font.pixelSize: Math.max(17, root.height * .025)
                font.weight: Font.DemiBold
            }
            WhiteText {
                anchors.horizontalCenter: parent.horizontalCenter
                text: shell.timeLine
                font.pixelSize: Math.min(116, root.height * .13)
                font.weight: Font.DemiBold
                font.letterSpacing: -4
                color: "#eaf0f4"
            }
        }
        Column {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: Math.max(19, Math.min(parent.height * .075, 70))
            spacing: 8
            Image {
                anchors.horizontalCenter: parent.horizontalCenter
                source: shell.assets + "logo96.png"
                width: 54
                height: 54
            }
            WhiteText {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "AirCursor"
                font.pixelSize: 20
                font.weight: Font.DemiBold
            }
            Button {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: shell.passwordRequired
                text: "Sign in to AirCursor"
                onClicked: shell.signIn()
            }
            WhiteText {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: !shell.passwordRequired
                text: "Resume from your Windows session"
                font.pixelSize: 12
            }
        }
    }
    Rectangle {
        visible: root.notice !== "" && !root.locked
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: root.dockSize + 42
        color: "#e52b3945"
        width: Math.min(root.width - 32, toastMsg.implicitWidth + 32)
        height: 42
        radius: 13
        WhiteText {
            id: toastMsg
            anchors.centerIn: parent
            width: Math.min(implicitWidth, root.width - 64)
            text: root.notice
            font.pixelSize: 13
            elide: Text.ElideRight
        }
    }
    Timer {
        id: noticeTimer
        interval: 4500
        onTriggered: root.notice = ""
    }
}
