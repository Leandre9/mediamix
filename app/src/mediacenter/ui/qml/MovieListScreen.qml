import QtQuick

// Grille des films. Flèches = se déplacer, Entrée = lancer le film, Retour = revenir.
FocusScope {
    id: screen

    required property QtObject library
    signal back

    Accessible.role: Accessible.Pane
    Accessible.name: "Films"

    Keys.onPressed: (event) => {
        if (event.key === Qt.Key_Escape || event.key === Qt.Key_Back
                || event.key === Qt.Key_Backspace) {
            screen.back();
            event.accepted = true;
        }
    }

    Text {
        id: heading
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.margins: 64
        text: "Films"
        color: "#ffffff"
        font.pixelSize: 64
        font.bold: true
        Accessible.role: Accessible.Heading
        Accessible.name: text
    }

    GridView {
        id: grid
        objectName: "movieGrid"
        anchors.top: heading.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: 64
        anchors.topMargin: 32
        cellWidth: 320
        cellHeight: 540
        clip: true
        focus: true
        model: screen.library.model
        keyNavigationWraps: false
        highlightFollowsCurrentItem: false
        visible: count > 0
        onCountChanged: if (count > 0 && currentIndex < 0) currentIndex = 0

        Accessible.role: Accessible.List
        Accessible.name: "Liste des films"

        Keys.onPressed: (event) => {
            if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                screen.library.play(grid.currentIndex);
                event.accepted = true;
            }
        }

        delegate: Item {
            id: card

            required property int index
            required property string title
            required property string year
            required property string poster
            required property string accessibleName
            required property string resume

            readonly property bool selected: GridView.isCurrentItem && grid.activeFocus

            width: grid.cellWidth
            height: grid.cellHeight

            Accessible.role: Accessible.ListItem
            Accessible.name: card.accessibleName
            Accessible.selected: GridView.isCurrentItem

            Rectangle {
                id: frame
                x: 8
                y: 8
                width: 280
                height: 420
                radius: 12
                color: "#26303a"
                scale: card.selected ? 1.06 : 1.0
                border.width: card.selected ? 6 : 0
                border.color: "#ffcc33"
                z: card.selected ? 1 : 0

                Behavior on scale { NumberAnimation { duration: 120 } }

                Image {
                    anchors.fill: parent
                    anchors.margins: frame.border.width
                    source: card.poster
                    fillMode: Image.PreserveAspectCrop
                    visible: card.poster !== "" && status === Image.Ready
                    asynchronous: true
                }

                // Sans affiche : le titre en grand, lisible à distance.
                Text {
                    anchors.fill: parent
                    anchors.margins: 24
                    visible: card.poster === ""
                    text: card.title
                    color: "#ffffff"
                    font.pixelSize: 36
                    font.bold: true
                    wrapMode: Text.WordWrap
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }

            Column {
                anchors.top: frame.bottom
                anchors.topMargin: 32
                x: frame.x
                width: frame.width
                Text {
                    width: parent.width
                    text: card.title
                    elide: Text.ElideRight
                    color: "#ffffff"
                    font.pixelSize: 30
                    font.bold: card.selected
                }
                Text {
                    text: card.year
                    color: "#e6e6e6"
                    font.pixelSize: 26
                }
                // Film entamé : Entrée le reprend là où il avait été arrêté.
                Text {
                    objectName: "resumeHint"
                    visible: card.resume !== ""
                    text: "▶ " + card.resume
                    color: "#ffd166"
                    font.pixelSize: 26
                }
            }
        }
    }

    // Chargement, médiathèque vide ou erreur : un message lisible à distance.
    Text {
        objectName: "movieMessage"
        anchors.centerIn: parent
        width: Math.min(parent.width - 128, 1400)
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        visible: grid.count === 0 || screen.library.errorMessage !== ""
        text: screen.library.errorMessage !== "" ? screen.library.errorMessage
            : screen.library.loading ? "Chargement des films…"
            : "Aucun film dans la médiathèque pour le moment."
        color: "#ffffff"
        font.pixelSize: 40
        Accessible.role: Accessible.StaticText
        Accessible.name: text
    }
}
