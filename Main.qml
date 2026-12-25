import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtMultimedia

ApplicationWindow {
    id: win
    required property var api
    property bool inLibrary: false
    property int category: 0
    property var picked: null
    property var choices: []
    property string previewUrl: ""
    property string note: ""
    property bool noteBad: false
    readonly property color ink: "#f0f0f3"
    readonly property color dim: "#9a9ca3"
    readonly property color line: "#24ffffff"

    width: 1240; height: 800; minimumWidth: 720; minimumHeight: 480
    visible: true; title: "Wallpaper Market"; color: "#f0101113"
    font.pixelSize: 14

    function browse(i) { category = i; inLibrary = false; search.text = ""; api.browse(api.categories[i].path) }
    function showLibrary() { inLibrary = true; shelf.clear(); for (const f of api.library()) shelf.append(f) }
    function pick(card) { choices = []; previewUrl = ""; picked = card; api.open(card.id, card.page, card.preview) }

    function closePick() { picked = null }

    Component.onCompleted: api.browse("")
    ListModel { id: store }
    ListModel { id: shelf }
    Timer { id: noteTimer; interval: 5000; onTriggered: win.note = "" }
    Connections {
        target: win.api
        function onCards(list, fresh) { if (fresh) { store.clear(); grid.positionViewAtBeginning() }
            for (const c of list) store.append(Object.assign({ picture: "" }, c)) }
        function onThumb(key, url) { for (let i = 0; i < store.count; i++) if (store.get(i).id === key) store.setProperty(i, "picture", url) }
        function onDetails(key, list) { if (win.picked && win.picked.id === key) win.choices = list }
        function onPreview(key, url) { if (win.picked && win.picked.id === key) win.previewUrl = url }
        function onMessage(text, bad) { win.note = text; win.noteBad = bad; noteTimer.restart(); if (win.inLibrary) win.showLibrary() }
    }

    component Btn: Button {
        id: b
        property bool strong: false
        implicitHeight: 40; leftPadding: 18; rightPadding: 18
        opacity: enabled ? 1 : .4
        contentItem: Text { text: b.text; color: b.strong ? "#101113" : win.ink; font.pixelSize: 14; font.weight: Font.Medium
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
        background: Rectangle { color: b.strong ? (b.hovered ? "#ffffff" : "#dfe0e4") : b.hovered ? "#22ffffff" : "#12ffffff"
            border.color: b.activeFocus ? win.ink : win.line; border.width: b.strong && !b.activeFocus ? 0 : 1 }
    }
    component Tab: AbstractButton {
        id: t
        property bool on: false
        implicitHeight: 36; Layout.fillWidth: true
        contentItem: Text { text: t.text; leftPadding: 14; color: t.on ? win.ink : win.dim; font.pixelSize: 14; verticalAlignment: Text.AlignVCenter }
        background: Rectangle { color: t.on ? "#1cffffff" : t.hovered || t.activeFocus ? "#0effffff" : "transparent"
            Rectangle { width: 2; height: parent.height; color: win.ink; visible: t.on } }
    }

    RowLayout {
        anchors.fill: parent; spacing: 0
        Rectangle {
            Layout.fillHeight: true; Layout.preferredWidth: 200; color: "#30000000"
            Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: win.line }
            Flickable {
                anchors.fill: parent; contentHeight: side.height + 24; clip: true
                ColumnLayout {
                    id: side; width: parent.width - 1; y: 16; spacing: 2
                    Text { text: "Wallpaper Market"; color: win.ink; font.pixelSize: 16; font.weight: Font.DemiBold; Layout.leftMargin: 14; Layout.bottomMargin: 14 }
                    Tab { text: "My wallpapers"; on: win.inLibrary; onClicked: win.showLibrary() }
                    Text { text: "Browse"; color: win.dim; font.pixelSize: 12; Layout.leftMargin: 14; Layout.topMargin: 16; Layout.bottomMargin: 4 }
                    Repeater { model: win.api.categories
                        Tab { required property var modelData; required property int index; text: modelData.name
                            on: !win.inLibrary && win.category === index; onClicked: win.browse(index) } }
                }
            }
        }
        ColumnLayout {
            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 0
            RowLayout {
                Layout.fillWidth: true; Layout.margins: 16; spacing: 10
                TextField {
                    id: search; Layout.fillWidth: true; implicitHeight: 40; leftPadding: 14; color: win.ink; font.pixelSize: 14
                    placeholderText: "Search live wallpapers"; placeholderTextColor: win.dim
                    background: Rectangle { color: "#12ffffff"; border.color: search.activeFocus ? win.ink : win.line }
                    onAccepted: { win.inLibrary = false; win.category = text.trim() ? -1 : 0; win.api.search(text) }
                }
                Btn { text: "Open folder"; visible: win.inLibrary; onClicked: win.api.openFolder() }
            }
            Rectangle { visible: !win.api.ready; Layout.fillWidth: true; Layout.leftMargin: 16; Layout.rightMargin: 16; Layout.bottomMargin: 12; implicitHeight: 44; color: "#30e0564f"
                Text { anchors.centerIn: parent; color: win.ink; text: "Install the Smart Video Wallpaper Reborn plugin first, then wallpapers can be set from here" } }
            GridView {
                id: grid
                readonly property int cols: Math.max(2, Math.floor((width - 4) / 270))
                Layout.fillWidth: true; Layout.fillHeight: true; Layout.leftMargin: 16; Layout.rightMargin: 4
                clip: true; model: win.inLibrary ? shelf : store; cacheBuffer: 600
                cellWidth: Math.max(120, Math.floor((width - 14) / cols)); cellHeight: (cellWidth - 12) * 9 / 16 + 46
                ScrollBar.vertical: ScrollBar { contentItem: Rectangle { implicitWidth: 6; color: "#50ffffff" } }
                onContentYChanged: if (!win.inLibrary && contentHeight > 0 && contentY + height > contentHeight - 500) win.api.loadMore()
                delegate: AbstractButton {
                    id: card
                    required property var model
                    readonly property bool active: win.inLibrary && model.file === win.api.activeFile
                    width: grid.cellWidth - 12; height: grid.cellHeight - 12
                    Accessible.name: model.title
                    onClicked: win.inLibrary ? win.api.use(model.file, model.title)
                                             : win.pick({ id: model.id, slug: model.slug, page: model.page, title: model.title, preview: model.preview, picture: model.picture })
                    background: Rectangle { color: card.hovered ? "#1cffffff" : "#0cffffff"; border.color: card.active || card.activeFocus ? win.ink : card.hovered ? "#50ffffff" : win.line }
                    contentItem: Item {
                        Item {
                            id: shot; x: 1; y: 1; width: parent.width - 2; height: parent.height - 34; clip: true
                            Image { anchors.fill: parent; fillMode: Image.PreserveAspectCrop; asynchronous: true; source: win.inLibrary ? "" : (card.model.picture || "") }
                            Loader { anchors.fill: parent; active: win.inLibrary; sourceComponent: Component {
                                Item { VideoOutput { id: vo; anchors.fill: parent; fillMode: VideoOutput.PreserveAspectCrop }
                                    MediaPlayer { id: mp; videoOutput: vo; source: card.model.url || ""; loops: MediaPlayer.Infinite
                                        Component.onCompleted: pause()
                                        readonly property bool over: card.hovered
                                        onOverChanged: over ? play() : pause() } } } }
                            Rectangle { visible: card.model.is4k === true || card.active; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 8
                                width: tag.width + 12; height: 20; color: "#b0000000"
                                Text { id: tag; anchors.centerIn: parent; color: win.ink; font.pixelSize: 11; text: card.active ? "In use" : "4K" } }
                        }
                        Text { anchors.bottom: parent.bottom; x: 10; width: parent.width - 20 - extra.width; height: 33; verticalAlignment: Text.AlignVCenter
                            text: card.model.title; color: win.ink; elide: Text.ElideRight; font.pixelSize: 13 }
                        Text { id: extra; anchors.bottom: parent.bottom; anchors.right: parent.right; anchors.rightMargin: 10; height: 33; verticalAlignment: Text.AlignVCenter
                            text: win.inLibrary ? (card.model.size || "") : ""; color: win.dim; font.pixelSize: 12 }
                    }
                }
                Text { anchors.centerIn: parent; visible: grid.count === 0; color: win.dim; horizontalAlignment: Text.AlignHCenter
                    text: win.inLibrary ? "Wallpapers you download show up here" : win.api.loading ? "Loading wallpapers" : "Nothing found. Try another search." }
            }
        }
    }

    Rectangle {   // one wallpaper
        anchors.fill: parent; visible: !!win.picked; color: "#d8000000"
        MouseArea { anchors.fill: parent; hoverEnabled: true; onClicked: win.picked = null; onWheel: w => w.accepted = true }
        Shortcut { sequence: "Escape"; enabled: !!win.picked; onActivated: win.picked = null }
        Rectangle {
            anchors.centerIn: parent; width: Math.min(parent.width - 60, 900, (parent.height - 160) * 16 / 9); height: body.height; color: "#1a1b1e"; border.color: win.line
            MouseArea { anchors.fill: parent }
            ColumnLayout {
                id: body; width: parent.width; spacing: 0
                Item {
                    Layout.fillWidth: true; Layout.preferredHeight: width * 9 / 16; Layout.margins: 1; clip: true
                    Image { anchors.fill: parent; fillMode: Image.PreserveAspectCrop; source: win.picked ? win.picked.picture : "" }
                    VideoOutput { id: out; anchors.fill: parent; fillMode: VideoOutput.PreserveAspectCrop; visible: player.playbackState === MediaPlayer.PlayingState }
                    MediaPlayer { id: player; videoOutput: out; loops: MediaPlayer.Infinite; source: win.picked ? win.previewUrl : ""; onSourceChanged: if (source != "") play() }
                }
                RowLayout {
                    Layout.fillWidth: true; Layout.margins: 16; spacing: 10
                    Text { Layout.fillWidth: true; text: win.picked ? win.picked.title : ""; color: win.ink; font.pixelSize: 17; font.weight: Font.DemiBold; elide: Text.ElideRight }
                    Btn { text: "View on site"; onClicked: win.api.openPage(win.picked.page) }
                    Text { visible: win.choices.length === 0; text: "Loading"; color: win.dim }
                    Repeater { model: win.choices
                        Btn { required property var modelData; required property int index; strong: index === 0; enabled: win.api.downloading === "" && win.api.ready
                            text: "Set " + modelData.quality + (modelData.size ? "  ·  " + modelData.size : "")
                            onClicked: { win.api.get(modelData.url, win.picked.slug, modelData.quality, win.picked.title); win.picked = null } } }
                }
            }
        }
    }

    Rectangle {   // download and messages
        anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 20
        visible: win.api.downloading !== "" || win.note !== ""; width: Math.min(460, parent.width - 40); height: 52; color: "#f0232529"; border.color: win.line
        RowLayout { anchors.fill: parent; anchors.leftMargin: 16; anchors.rightMargin: 6; spacing: 10
            Text { Layout.fillWidth: true; elide: Text.ElideRight; color: win.noteBad && win.api.downloading === "" ? "#ff8d86" : win.ink
                text: win.api.downloading !== "" ? "Downloading " + win.api.downloading + "  " + Math.round(win.api.amount * 100) + "%" : win.note }
            Btn { visible: win.api.downloading !== ""; text: "Cancel"; onClicked: win.api.cancel() } }
        Rectangle { visible: win.api.downloading !== ""; anchors.bottom: parent.bottom; height: 2; width: parent.width * win.api.amount; color: win.ink }
    }
}
