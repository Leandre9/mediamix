import QtQuick

Window {
    id: window

    required property QtObject playback
    required property bool videoEnabled

    width: 1920
    height: 1080
    color: "#aa5a5a"
    visible: false
    title: "MediaMix"

    PlaybackScreen {
        objectName: "playbackScreen"
        anchors.fill: parent
        playback: window.playback
        videoEnabled: window.videoEnabled
    }
}
