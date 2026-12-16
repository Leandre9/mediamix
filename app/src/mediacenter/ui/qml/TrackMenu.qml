import QtQuick

// Menu de choix d'une piste (audio ou sous-titres), par-dessus la vidéo. Clavier :
// ↑ / ↓ = changer de piste, Entrée = choisir, Retour = fermer sans changer.
// La piste en cours est signalée par une coche et la mention « choix actuel », pas seulement
// par la couleur.
FocusScope {
    id: menu

    property string title
    property var tracks: []
    property string emptyText: "Aucune piste disponible"
    property Item returnFocusTo: null

    signal chosen(int trackId)

    visible: false
    width: 960
    height: panel.height

    Accessible.role: Accessible.Dialog
    Accessible.name: title

    function open(opener) {
        returnFocusTo = opener;
        visible = true;
        var index = 0;
        for (var i = 0; i < tracks.length; ++i) {
            if (tracks[i].selected)
                index = i;
        }
        focusOption(index);
        if (tracks.length === 0)
            menu.forceActiveFocus();
    }

    function close() {
        visible = false;
        if (returnFocusTo !== null)
            returnFocusTo.forceActiveFocus();
    }

    function focusOption(index) {
        var option = options.itemAt(index);
        if (option !== null)
            option.forceActiveFocus();
    }

    function currentIndex() {
        for (var i = 0; i < options.count; ++i) {
            if (options.itemAt(i).activeFocus)
                return i;
        }
        return -1;
    }

    Keys.onPressed: (event) => {
        var index = menu.currentIndex();
        switch (event.key) {
        case Qt.Key_Up:
            menu.focusOption(Math.max(0, index - 1));
            break;
        case Qt.Key_Down:
            menu.focusOption(Math.min(options.count - 1, index + 1));
            break;
        case Qt.Key_Return:
        case Qt.Key_Enter:
        case Qt.Key_Space:
            if (index >= 0) {
                menu.chosen(menu.tracks[index].id);
                menu.close();
            }
            break;
        case Qt.Key_Escape:
        case Qt.Key_Back:
        case Qt.Key_Backspace:
            menu.close();
            break;
        default:
            // Les autres touches (← / →…) restent dans le menu : le focus n'en sort qu'avec Retour.
            break;
        }
        event.accepted = true;
    }

    Rectangle {
        id: panel
        width: parent.width
        height: column.implicitHeight + 64
        radius: 16
        color: "#f2101418"
        border.color: "#f5f5f5"
        border.width: 2

        Column {
            id: column
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 32
            spacing: 12

            Text {
                text: menu.title
                color: "#ffffff"
                font.pixelSize: 40
                font.bold: true
                Accessible.role: Accessible.Heading
                Accessible.name: text
            }

            Text {
                visible: menu.tracks.length === 0
                text: menu.emptyText
                color: "#ffffff"
                font.pixelSize: 34
                Accessible.role: Accessible.StaticText
                Accessible.name: text
            }

            Repeater {
                id: options
                model: menu.tracks

                delegate: Rectangle {
                    id: option
                    required property var modelData
                    required property int index

                    objectName: "trackOption" + index
                    width: column.width
                    height: 80
                    radius: 12
                    color: activeFocus ? "#f5f5f5" : "transparent"
                    border.width: activeFocus ? 6 : 0
                    border.color: "#ffcc33"

                    Accessible.role: Accessible.RadioButton
                    Accessible.name: modelData.label
                    Accessible.checkable: true
                    Accessible.checked: modelData.selected
                    Accessible.focusable: true
                    Accessible.onPressAction: {
                        menu.chosen(modelData.id);
                        menu.close();
                    }

                    Row {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: parent.left
                        anchors.leftMargin: 24
                        spacing: 16

                        Text {
                            width: 48
                            text: option.modelData.selected ? "✓" : ""
                            color: option.activeFocus ? "#101418" : "#ffcc33"
                            font.pixelSize: 40
                            font.bold: true
                        }
                        Text {
                            text: option.modelData.label
                                  + (option.modelData.selected ? " — choix actuel" : "")
                            color: option.activeFocus ? "#101418" : "#ffffff"
                            font.pixelSize: 34
                            font.bold: option.activeFocus
                        }
                    }
                }
            }
        }
    }
}
