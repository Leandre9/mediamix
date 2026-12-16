import QtQuick
import MediaMix.Player

// Écran de lecture plein écran. Clavier :
//  - bandeau masqué : Entrée = lecture / pause, ← / → = reculer / avancer,
//    ↑ / ↓ = afficher le bandeau, Retour = quitter la lecture ;
//  - bandeau affiché : ← / → = changer de bouton, Entrée = activer, ↓ ou Retour = masquer.
FocusScope {
    id: screen

    required property QtObject playback
    property bool videoEnabled: false
    property bool controlsShown: false

    readonly property int seekBackSeconds: 10
    readonly property int seekForwardSeconds: 30

    visible: playback.active
    onVisibleChanged: {
        if (visible) {
            keySink.forceActiveFocus();
            screen.showControls();
        } else {
            screen.controlsShown = false;
        }
    }

    function showControls() {
        controlsShown = true;
        playPauseButton.forceActiveFocus();
        hideTimer.restart();
    }

    function hideControls() {
        controlsShown = false;
        // Le focus quitte les boutons : les touches remontent jusqu'aux raccourcis de l'écran.
        keySink.forceActiveFocus();
    }

    function isBackKey(key) {
        return key === Qt.Key_Escape || key === Qt.Key_Back || key === Qt.Key_Backspace;
    }

    Accessible.role: Accessible.Pane
    Accessible.name: "Lecture : " + playback.title

    Rectangle {
        anchors.fill: parent
        color: "#000000"
    }

    // Reçoit le focus quand le bandeau est masqué ; ne traite aucune touche elle-même.
    Item {
        id: keySink
        focus: true
    }

    Loader {
        id: videoLoader
        anchors.fill: parent
        active: screen.videoEnabled
        sourceComponent: MpvVideoItem {
            objectName: "video"
        }
    }

    // Masque le bandeau après quelques secondes sans touche, sauf en pause ou en cas d'erreur.
    Timer {
        id: hideTimer
        interval: 5000
        onTriggered: {
            if (!screen.playback.paused && screen.playback.errorMessage === "" && !trackMenu.visible)
                screen.hideControls();
        }
    }

    Keys.onPressed: (event) => {
        hideTimer.restart();
        if (screen.isBackKey(event.key)) {
            if (screen.controlsShown && screen.playback.errorMessage === "")
                screen.hideControls();
            else
                screen.playback.close();
            event.accepted = true;
            return;
        }
        if (screen.controlsShown) {
            if (event.key === Qt.Key_Down) {
                screen.hideControls();
                event.accepted = true;
            }
            return;
        }
        switch (event.key) {
        case Qt.Key_Return:
        case Qt.Key_Enter:
        case Qt.Key_Space:
            screen.playback.togglePause();
            break;
        case Qt.Key_Left:
            screen.playback.seekBy(-screen.seekBackSeconds);
            break;
        case Qt.Key_Right:
            screen.playback.seekBy(screen.seekForwardSeconds);
            break;
        case Qt.Key_Up:
        case Qt.Key_Down:
            break;
        default:
            return;
        }
        screen.showControls();
        event.accepted = true;
    }

    // Bandeau de contrôle, par-dessus la vidéo.
    Rectangle {
        id: controls
        objectName: "controls"
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: content.implicitHeight + 96
        visible: screen.controlsShown
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#00000000" }
            GradientStop { position: 0.35; color: "#d9000000" }
            GradientStop { position: 1.0; color: "#f2000000" }
        }

        Column {
            id: content
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.margins: 64
            spacing: 24

            Row {
                spacing: 24
                Text {
                    text: screen.playback.title
                    color: "#ffffff"
                    font.pixelSize: 48
                    font.bold: true
                    Accessible.role: Accessible.Heading
                    Accessible.name: text
                }
                // L'état est écrit en toutes lettres, pas seulement porté par une icône.
                Text {
                    anchors.baseline: parent.children[0].baseline
                    text: screen.playback.paused ? "En pause" : "Lecture"
                    color: "#ffcc33"
                    font.pixelSize: 34
                    Accessible.role: Accessible.StaticText
                    Accessible.name: text
                }
            }

            Item {
                width: parent.width
                height: 16
                Accessible.role: Accessible.ProgressBar
                Accessible.name: "Progression : " + screen.playback.positionText
                                 + " sur " + screen.playback.durationText

                Rectangle {
                    anchors.fill: parent
                    radius: 8
                    color: "#59ffffff"
                }
                Rectangle {
                    width: parent.width * screen.playback.progress
                    height: parent.height
                    radius: 8
                    color: "#ffcc33"
                }
            }

            Text {
                text: screen.playback.positionText + " / " + screen.playback.durationText
                color: "#ffffff"
                font.pixelSize: 34
            }

            Row {
                spacing: 32

                ControlButton {
                    id: backButton
                    objectName: "seekBackButton"
                    label: "Reculer de " + screen.seekBackSeconds + " s"
                    KeyNavigation.right: playPauseButton
                    onActivated: screen.playback.seekBy(-screen.seekBackSeconds)
                }
                ControlButton {
                    id: playPauseButton
                    objectName: "playPauseButton"
                    label: screen.playback.paused ? "Reprendre" : "Pause"
                    KeyNavigation.left: backButton
                    KeyNavigation.right: forwardButton
                    onActivated: screen.playback.togglePause()
                }
                ControlButton {
                    id: forwardButton
                    objectName: "seekForwardButton"
                    label: "Avancer de " + screen.seekForwardSeconds + " s"
                    KeyNavigation.left: playPauseButton
                    KeyNavigation.right: audioButton
                    onActivated: screen.playback.seekBy(screen.seekForwardSeconds)
                }
                ControlButton {
                    id: audioButton
                    objectName: "audioTracksButton"
                    label: "Pistes audio"
                    KeyNavigation.left: forwardButton
                    KeyNavigation.right: subtitlesButton
                    onActivated: trackMenu.openFor("audio", audioButton)
                }
                ControlButton {
                    id: subtitlesButton
                    objectName: "subtitlesButton"
                    label: "Sous-titres"
                    KeyNavigation.left: audioButton
                    onActivated: trackMenu.openFor("subtitles", subtitlesButton)
                }
            }
        }
    }

    // Choix de la piste audio ou des sous-titres, ouvert depuis le bandeau.
    TrackMenu {
        id: trackMenu
        objectName: "trackMenu"
        property string kind: "audio"
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: controls.top
        title: kind === "audio" ? "Pistes audio" : "Sous-titres"
        tracks: kind === "audio" ? screen.playback.audioTracks : screen.playback.subtitleTracks
        onChosen: (trackId) => kind === "audio" ? screen.playback.selectAudioTrack(trackId)
                                                : screen.playback.selectSubtitleTrack(trackId)

        function openFor(newKind, opener) {
            kind = newKind;
            open(opener);
        }
    }

    // Erreur de lecture : message lisible à distance, annoncé par le lecteur d'écran.
    Rectangle {
        objectName: "errorPanel"
        anchors.centerIn: parent
        width: Math.min(parent.width - 128, 1400)
        height: errorColumn.implicitHeight + 96
        radius: 16
        color: "#e6101418"
        border.color: "#ffffff"
        border.width: 2
        visible: screen.playback.errorMessage !== ""

        Accessible.role: Accessible.AlertMessage
        Accessible.name: screen.playback.errorMessage

        Column {
            id: errorColumn
            anchors.centerIn: parent
            width: parent.width - 96
            spacing: 24
            Text {
                width: parent.width
                text: screen.playback.errorMessage
                wrapMode: Text.WordWrap
                color: "#ffffff"
                font.pixelSize: 40
            }
            Text {
                width: parent.width
                text: "Appuyez sur Retour pour revenir."
                color: "#ffcc33"
                font.pixelSize: 34
            }
        }
    }
}
