import QtQuick

// Bouton du bandeau de lecture, pensé pour la télécommande et le clavier :
// le focus se voit de loin (fond clair, contour épais, agrandissement), pas seulement par la couleur.
Rectangle {
    id: button

    property string label
    signal activated

    implicitWidth: text.implicitWidth + 64
    implicitHeight: 88
    radius: 12
    activeFocusOnTab: enabled
    scale: activeFocus ? 1.08 : 1.0
    color: activeFocus ? "#f5f5f5" : "#26000000"
    border.width: activeFocus ? 6 : 2
    border.color: activeFocus ? "#ffcc33" : (enabled ? "#f5f5f5" : "#8a8a8a")

    Behavior on scale { NumberAnimation { duration: 120 } }

    Accessible.role: Accessible.Button
    Accessible.name: label
    Accessible.focusable: enabled
    Accessible.onPressAction: if (enabled) activated()

    Keys.onPressed: (event) => {
        if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space) {
            button.activated();
            event.accepted = true;
        }
    }

    Text {
        id: text
        anchors.centerIn: parent
        text: button.label
        font.pixelSize: 34
        font.bold: button.activeFocus
        color: button.activeFocus ? "#101418" : (button.enabled ? "#ffffff" : "#8a8a8a")
    }
}
