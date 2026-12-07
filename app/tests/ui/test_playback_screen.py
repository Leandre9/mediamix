from collections.abc import Iterator

import pytest
from PySide6.QtCore import QObject, Qt
from PySide6.QtQuick import QQuickItem
from pytestqt.qtbot import QtBot

from mediacenter.player import FakePlayer, PlaybackState
from mediacenter.ui import MainWindow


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
    assert isinstance(found, QQuickItem), name
    return found


def press(qtbot: QtBot, window: MainWindow, key: Qt.Key) -> None:
    qtbot.keyClick(window.window, key)


def start(qtbot: QtBot, window: MainWindow, player: FakePlayer) -> None:
    window.play("file:///films/sintel.mkv", "Sintel")
    player.simulate_progress(60, duration=600)
    qtbot.waitUntil(lambda: item(window, "playbackScreen").isVisible())


def test_screen_hidden_until_playback(main_window: MainWindow) -> None:
    assert not item(main_window, "playbackScreen").isVisible()


def test_playback_opens_screen_with_controls_focused(
    qtbot: QtBot, main_window: MainWindow, player: FakePlayer
) -> None:
    start(qtbot, main_window, player)

    assert item(main_window, "controls").isVisible()
    assert item(main_window, "playPauseButton").hasActiveFocus()


def test_controls_navigation_with_arrows_and_enter(
    qtbot: QtBot, main_window: MainWindow, player: FakePlayer
) -> None:
    start(qtbot, main_window, player)

    press(qtbot, main_window, Qt.Key.Key_Return)
    assert player.state is PlaybackState.PAUSED

    press(qtbot, main_window, Qt.Key.Key_Right)
    assert item(main_window, "seekForwardButton").hasActiveFocus()
    press(qtbot, main_window, Qt.Key.Key_Return)
    assert player.position == 90

    press(qtbot, main_window, Qt.Key.Key_Left)
    press(qtbot, main_window, Qt.Key.Key_Left)
    assert item(main_window, "seekBackButton").hasActiveFocus()
    press(qtbot, main_window, Qt.Key.Key_Return)
    assert player.position == 80


def test_hidden_controls_shortcuts(
    qtbot: QtBot, main_window: MainWindow, player: FakePlayer
) -> None:
    start(qtbot, main_window, player)
    press(qtbot, main_window, Qt.Key.Key_Down)
    assert not item(main_window, "controls").isVisible()

    press(qtbot, main_window, Qt.Key.Key_Right)
    assert player.position == 90
    assert item(main_window, "controls").isVisible()

    press(qtbot, main_window, Qt.Key.Key_Escape)
    press(qtbot, main_window, Qt.Key.Key_Left)
    assert player.position == 80

    press(qtbot, main_window, Qt.Key.Key_Escape)
    press(qtbot, main_window, Qt.Key.Key_Return)
    assert player.state is PlaybackState.PAUSED


def test_back_hides_controls_then_leaves_playback(
    qtbot: QtBot, main_window: MainWindow, player: FakePlayer
) -> None:
    start(qtbot, main_window, player)

    press(qtbot, main_window, Qt.Key.Key_Escape)
    assert not item(main_window, "controls").isVisible()
    assert main_window.playback.active

    press(qtbot, main_window, Qt.Key.Key_Escape)
    assert not main_window.playback.active
    assert not item(main_window, "playbackScreen").isVisible()
    assert player.state is PlaybackState.STOPPED


def test_end_of_media_leaves_playback(
    qtbot: QtBot, main_window: MainWindow, player: FakePlayer
) -> None:
    start(qtbot, main_window, player)
    player.simulate_end()

    qtbot.waitUntil(lambda: not item(main_window, "playbackScreen").isVisible())


def test_error_is_shown_and_back_leaves(
    qtbot: QtBot, main_window: MainWindow, player: FakePlayer
) -> None:
    start(qtbot, main_window, player)
    player.simulate_error("fichier introuvable")

    assert item(main_window, "errorPanel").isVisible()
    press(qtbot, main_window, Qt.Key.Key_Escape)
    assert not main_window.playback.active


def test_home_shown_after_playback_and_back_quits(
    qtbot: QtBot, main_window: MainWindow, player: FakePlayer
) -> None:
    assert item(main_window, "home").isVisible()
    start(qtbot, main_window, player)
    assert not item(main_window, "home").isVisible()

    player.simulate_end()
    qtbot.waitUntil(lambda: item(main_window, "home").isVisible())
    assert item(main_window, "home").hasActiveFocus()

    with qtbot.waitSignal(main_window.engine.quit, timeout=1000):
        press(qtbot, main_window, Qt.Key.Key_Escape)
