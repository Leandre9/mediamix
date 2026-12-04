import asyncio
from collections.abc import Coroutine, Iterator
from typing import Any

import pytest
from PySide6.QtCore import QObject, Qt
from PySide6.QtQuick import QQuickItem
from pytestqt.qtbot import QtBot

from mediacenter.player import FakePlayer, PlaybackState
from mediacenter.services.movies import MovieService, MovieSummary
from mediacenter.ui import MainWindow

MOVIES = [
    MovieSummary(1, "Big Buck Bunny", 2008, None, "file:///films/bbb.mp4"),
    MovieSummary(2, "Sintel", 2010, None, "file:///films/sintel.mkv"),
    MovieSummary(3, "Tears of Steel", None, None, "smb://nas/tos.mkv"),
]


class FakeMovieService(MovieService):
    def __init__(self, movies: list[MovieSummary] | Exception) -> None:
        self.movies = movies

    async def list_movies(self) -> list[MovieSummary]:
        if isinstance(self.movies, Exception):
            raise self.movies
        return self.movies


def run_now(coro: Coroutine[Any, Any, None]) -> None:
    asyncio.run(coro)


def make_window(qtbot: QtBot, service: MovieService) -> tuple[MainWindow, FakePlayer]:
    player = FakePlayer()
    window = MainWindow(player, service, schedule=run_now)
    window.window.show()
    qtbot.waitExposed(window.window)
    qtbot.waitActive(window.window)
    qtbot.wait(10)
    return window, player


@pytest.fixture
def ui(qtbot: QtBot) -> Iterator[tuple[MainWindow, FakePlayer]]:
    window, player = make_window(qtbot, FakeMovieService(MOVIES))
    yield window, player
    window.dispose()


def item(window: MainWindow, name: str) -> QQuickItem:
    found = window.window.findChild(QObject, name)
    assert isinstance(found, QQuickItem), name
    return found


def press(qtbot: QtBot, window: MainWindow, key: Qt.Key) -> None:
    qtbot.keyClick(window.window, key)


def open_movies(qtbot: QtBot, window: MainWindow) -> QQuickItem:
    assert item(window, "moviesButton").hasActiveFocus()
    press(qtbot, window, Qt.Key.Key_Return)
    grid = item(window, "movieGrid")
    qtbot.waitUntil(lambda: grid.property("count") == len(MOVIES))
    return grid


def test_open_movie_list_from_home(qtbot: QtBot, ui: tuple[MainWindow, FakePlayer]) -> None:
    window, _ = ui
    grid = open_movies(qtbot, window)

    assert item(window, "movieList").isVisible()
    assert not item(window, "home").isVisible()
    assert grid.hasActiveFocus()
    assert grid.property("currentIndex") == 0
    assert not item(window, "movieMessage").isVisible()


def test_enter_plays_selected_movie_and_returns_to_list(
    qtbot: QtBot, ui: tuple[MainWindow, FakePlayer]
) -> None:
    window, player = ui
    grid = open_movies(qtbot, window)

    press(qtbot, window, Qt.Key.Key_Right)
    assert grid.property("currentIndex") == 1
    press(qtbot, window, Qt.Key.Key_Return)

    assert player.state is PlaybackState.PLAYING
    assert player.uri == "file:///films/sintel.mkv"
    assert window.playback.title == "Sintel"
    assert not item(window, "movieList").isVisible()

    player.simulate_end()
    qtbot.waitUntil(lambda: item(window, "movieList").isVisible())
    assert grid.hasActiveFocus()
    assert grid.property("currentIndex") == 1


def test_back_returns_home(qtbot: QtBot, ui: tuple[MainWindow, FakePlayer]) -> None:
    window, _ = ui
    open_movies(qtbot, window)

    press(qtbot, window, Qt.Key.Key_Escape)
    assert item(window, "home").isVisible()
    assert item(window, "moviesButton").hasActiveFocus()


@pytest.mark.parametrize(
    ("movies", "message"),
    [([], "Aucun film"), (OSError("disque absent"), "Impossible de lire la médiathèque")],
)
def test_empty_or_unreadable_library_shows_message(
    qtbot: QtBot, movies: list[MovieSummary] | Exception, message: str
) -> None:
    window, _ = make_window(qtbot, FakeMovieService(movies))
    try:
        press(qtbot, window, Qt.Key.Key_Return)
        label = item(window, "movieMessage")
        qtbot.waitUntil(label.isVisible)
        assert message in str(label.property("text"))
    finally:
        window.dispose()
