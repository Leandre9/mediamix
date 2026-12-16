"""Menu des pistes audio et sous-titres de l'écran de lecture."""

from collections.abc import Iterator

import pytest
from PySide6.QtCore import QObject, Qt
from PySide6.QtQuick import QQuickItem
from pytestqt.qtbot import QtBot

from mediacenter.player import FakePlayer, Track, TrackKind
from mediacenter.ui import MainWindow
from mediacenter.ui.playback import PlaybackController
from mediacenter.ui.tracks import SUBTITLES_OFF_ID, track_label

AUDIO_EN = Track(1, TrackKind.AUDIO, language="eng", codec="aac", selected=True)
AUDIO_FR = Track(2, TrackKind.AUDIO, language="fre", title="Doublage", codec="ac3")
SUB_FR = Track(1, TrackKind.SUBTITLE, language="fr", codec="subrip", external=True)


def test_track_labels() -> None:
    assert track_label(AUDIO_EN, 1) == "Anglais (AAC)"
    assert track_label(AUDIO_FR, 2) == "Français — Doublage (AC3)"
    assert track_label(SUB_FR, 1) == "Français (SRT, fichier externe)"
    assert track_label(Track(3, TrackKind.AUDIO, language="und"), 3) == "Piste 3"
    external = Track(5, TrackKind.SUBTITLE, title="Film.srt", codec="subrip", external=True)
    assert track_label(external, 2) == "Piste 2 (SRT, fichier externe)"
    assert track_label(Track(4, TrackKind.AUDIO, language="tlh"), 1) == "tlh"


def test_controller_exposes_choices_and_selects() -> None:
    player = FakePlayer()
    controller = PlaybackController(player)
    player.play("film.mkv")
    player.simulate_tracks([AUDIO_EN, AUDIO_FR, SUB_FR])

    assert [c["label"] for c in controller.audioTracks] == [
        "Anglais (AAC)",
        "Français — Doublage (AC3)",
    ]
    assert controller.subtitleTracks[0] == {
        "id": SUBTITLES_OFF_ID,
        "label": "Désactivés",
        "selected": True,
    }

    controller.selectSubtitleTrack(1)
    assert controller.subtitleTracks[1]["selected"]
    controller.selectSubtitleTrack(SUBTITLES_OFF_ID)
    assert controller.subtitleTracks[0]["selected"]


@pytest.fixture
def player() -> FakePlayer:
    return FakePlayer()


@pytest.fixture
def main_window(qtbot: QtBot, player: FakePlayer) -> Iterator[MainWindow]:
    window = MainWindow(player)
    window.window.show()
    qtbot.waitExposed(window.window)
    yield window
    window.dispose()


def item(window: MainWindow, name: str) -> QQuickItem:
    found = window.window.findChild(QObject, name)
    if found is None:  # éléments créés par un Repeater : enfants visuels seulement
        found = _find_visual(window.window.contentItem(), name)
    assert isinstance(found, QQuickItem), name
    return found


def _find_visual(root: QQuickItem, name: str) -> QQuickItem | None:
    for child in root.childItems():
        if child.objectName() == name:
            return child
        found = _find_visual(child, name)
        if found is not None:
            return found
    return None


def press(qtbot: QtBot, window: MainWindow, *keys: Qt.Key) -> None:
    for key in keys:
        qtbot.keyClick(window.window, key)


def start(qtbot: QtBot, window: MainWindow, player: FakePlayer) -> None:
    window.play("file:///films/sintel.mkv", "Sintel")
    player.simulate_tracks([AUDIO_EN, AUDIO_FR, SUB_FR])
    qtbot.waitUntil(lambda: item(window, "playbackScreen").isVisible())


def test_choose_audio_track_with_keyboard(
    qtbot: QtBot, main_window: MainWindow, player: FakePlayer
) -> None:
    start(qtbot, main_window, player)
    press(qtbot, main_window, Qt.Key.Key_Right, Qt.Key.Key_Right)
    assert item(main_window, "audioTracksButton").hasActiveFocus()

    press(qtbot, main_window, Qt.Key.Key_Return)
    assert item(main_window, "trackMenu").isVisible()
    assert item(main_window, "trackOption0").hasActiveFocus()  # piste en cours

    press(qtbot, main_window, Qt.Key.Key_Down, Qt.Key.Key_Return)
    assert [t.selected for t in player.audio_tracks] == [False, True]
    assert not item(main_window, "trackMenu").isVisible()
    assert item(main_window, "audioTracksButton").hasActiveFocus()


def test_disable_subtitles_and_back_closes_menu(
    qtbot: QtBot, main_window: MainWindow, player: FakePlayer
) -> None:
    start(qtbot, main_window, player)
    player.select_subtitle_track(1)
    press(qtbot, main_window, Qt.Key.Key_Right, Qt.Key.Key_Right, Qt.Key.Key_Right)
    assert item(main_window, "subtitlesButton").hasActiveFocus()

    press(qtbot, main_window, Qt.Key.Key_Return)
    assert item(main_window, "trackOption1").hasActiveFocus()  # sous-titre affiché

    press(qtbot, main_window, Qt.Key.Key_Escape)
    assert not item(main_window, "trackMenu").isVisible()
    assert main_window.playback.active  # Retour ferme le menu, pas la lecture
    assert item(main_window, "subtitlesButton").hasActiveFocus()

    press(qtbot, main_window, Qt.Key.Key_Return, Qt.Key.Key_Up, Qt.Key.Key_Return)
    assert not any(t.selected for t in player.subtitle_tracks)
