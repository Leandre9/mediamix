import QtQuick

Window {
    id: window

    required property QtObject playback
    required property bool videoEnabled

    width: 1920
    height: 1080
    color: "#101418"
    visible: false
    title: "MediaMix"

    // Accueil provisoire, en attendant l'écran d'accueil et la médiathèque :
    // affiché au démarrage et à la fin d'une lecture. Retour quitte l'application.
    FocusScope {
        id: home
        objectName: "home"
        anchors.fill: parent
        visible: !window.playback.active
        focus: true

        onVisibleChanged: if (visible) home.forceActiveFocus()

        Accessible.role: Accessible.Pane
        Accessible.name: "Accueil MediaMix"

        Keys.onPressed: (event) => {
            if (event.key === Qt.Key_Escape || event.key === Qt.Key_Back
                    || event.key === Qt.Key_Backspace) {
                Qt.quit();
                event.accepted = true;
            }
        }

        Column {
            anchors.centerIn: parent
            spacing: 32

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "MediaMix"
                color: "#ffffff"
                font.pixelSize: 96
                font.bold: true
                Accessible.role: Accessible.Heading
                Accessible.name: text
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "La médiathèque arrive bientôt."
                color: "#e6e6e6"
                font.pixelSize: 40
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "Appuyez sur Retour pour quitter."
                color: "#ffcc33"
                font.pixelSize: 40
            }
        }
    }

    PlaybackScreen {
        objectName: "playbackScreen"
        anchors.fill: parent
        playback: window.playback
        videoEnabled: window.videoEnabled
    }
}
