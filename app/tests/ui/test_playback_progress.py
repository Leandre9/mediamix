"""Sauvegarde de la position pendant la lecture (reprise de lecture)."""

import asyncio
from collections.abc import Coroutine
from typing import Any

from mediacenter.player import FakePlayer
from mediacenter.services.movies import MovieSummary
from mediacenter.ui.movies import (
    AccessibleNameRole,
    MovieLibraryController,
    MovieListModel,
    ResumeRole,
)
from mediacenter.ui.playback import SAVE_EVERY_S, PlaybackController


class RecordingProgress:
    """Faux ``ProgressService`` : note les positions sauvegardées."""

    def __init__(self) -> None:
        self.saved: list[tuple[int, float, float | None]] = []

    async def save_position(
        self, media_id: int, position_s: float, duration_s: float | None
    ) -> bool:
        self.saved.append((media_id, position_s, duration_s))
        return False


def run_now(coroutine: Coroutine[Any, Any, None]) -> None:
    asyncio.run(coroutine)


def make_controller() -> tuple[PlaybackController, FakePlayer, RecordingProgress]:
    player = FakePlayer()
    progress = RecordingProgress()
    controller = PlaybackController(player, progress, run_now)  # type: ignore[arg-type]
    return controller, player, progress


def test_position_is_saved_regularly() -> None:
    controller, player, progress = make_controller()
    controller.play("file:///films/sintel.mkv", "Sintel", media_id=7)

    for second in range(1, 26):
        player.simulate_progress(float(second), 888.0)

    assert [position for _, position, _ in progress.saved] == [SAVE_EVERY_S, 2 * SAVE_EVERY_S]
    assert all(media_id == 7 for media_id, _, _ in progress.saved)


def test_position_is_saved_when_playback_is_closed() -> None:
    controller, player, progress = make_controller()
    controller.play("file:///films/sintel.mkv", "Sintel", start=120.0, media_id=7)
    player.simulate_progress(123.5, 888.0)

    controller.close()

    assert progress.saved[-1] == (7, 123.5, 888.0)


def test_end_of_media_saves_full_duration() -> None:
    controller, player, progress = make_controller()
    controller.play("file:///films/sintel.mkv", "Sintel", media_id=7)
    player.simulate_progress(887.0, 888.0)

    player.simulate_end()

    assert progress.saved[-1] == (7, 888.0, 888.0)
    assert not controller.active


def test_file_outside_the_library_is_not_tracked() -> None:
    controller, player, progress = make_controller()
    controller.play("file:///tmp/clip.mkv", "clip")
    player.simulate_progress(30.0, 60.0)
    controller.close()

    assert progress.saved == []


def test_started_movie_resumes_at_saved_position() -> None:
    controller, player, _ = make_controller()
    library = MovieLibraryController(None, controller)
    library.model.set_movies(
        [
            MovieSummary(7, "Sintel", 2010, None, "file:///films/sintel.mkv", resume_s=312.0),
            MovieSummary(8, "Spring", 2019, None, "file:///films/spring.webm"),
        ]
    )

    library.play(0)
    assert (player.uri, player.position) == ("file:///films/sintel.mkv", 312.0)

    library.play(1)
    assert (player.uri, player.position) == ("file:///films/spring.webm", 0.0)


def test_resume_hint_in_the_model() -> None:
    model = MovieListModel()
    model.set_movies([MovieSummary(7, "Sintel", 2010, None, "file:///s.mkv", resume_s=312.0)])
    index = model.index(0)

    assert model.data(index, ResumeRole) == "Reprendre à 5:12"
    assert model.data(index, AccessibleNameRole) == "Sintel, 2010, reprise à 5:12"
