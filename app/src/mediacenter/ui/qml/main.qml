import QtQuick

Window {
    id: window

    required property QtObject playback
    required property QtObject library
    required property bool videoEnabled

    // Écran affiché quand aucune lecture n'est en cours : "home" ou "movies".
    property string screen: "home"

    width: 1920
    height: 1080
    color: "#101418"
    visible: false
    title: "MediaMix"

    function showScreen(name) {
        screen = name;
        if (name === "movies")
            window.library.refresh();
        focusCurrentScreen();
    }

    function focusCurrentScreen() {
        if (screen === "movies")
            movieList.forceActiveFocus();
        else
            home.forceActiveFocus();
    }

    Connections {
        target: window.playback
        function onActiveChanged() {
            if (!window.playback.active)
                window.focusCurrentScreen();
        }
    }

    // Accueil provisoire, en attendant l'écran d'accueil complet. Retour quitte l'application.
    FocusScope {
        id: home
        objectName: "home"
        anchors.fill: parent
        visible: window.screen === "home" && !window.playback.active
        focus: true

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
            spacing: 48

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "MediaMix"
                color: "#ffffff"
                font.pixelSize: 96
                font.bold: true
                Accessible.role: Accessible.Heading
                Accessible.name: text
            }
            ControlButton {
                id: moviesButton
                objectName: "moviesButton"
                anchors.horizontalCenter: parent.horizontalCenter
                label: "Films"
                focus: true
                onActivated: window.showScreen("movies")
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "Appuyez sur Retour pour quitter."
                color: "#ffcc33"
                font.pixelSize: 34
            }
        }
    }

    MovieListScreen {
        id: movieList
        objectName: "movieList"
        anchors.fill: parent
        visible: window.screen === "movies" && !window.playback.active
        library: window.library
        onBack: window.showScreen("home")
    }

    PlaybackScreen {
        objectName: "playbackScreen"
        anchors.fill: parent
        playback: window.playback
        videoEnabled: window.videoEnabled
    }
}
