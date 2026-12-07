import pytest

from mediacenter.player import FakePlayer
from mediacenter.ui.playback import PLAYER_UNAVAILABLE, PlaybackController, format_time


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [(None, "--:--"), (0, "0:00"), (9.9, "0:09"), (75, "1:15"), (3600, "1:00:00"), (-3, "0:00")],
)
def test_format_time(seconds: float | None, expected: str) -> None:
    assert format_time(seconds) == expected


@pytest.fixture
def player() -> FakePlayer:
    return FakePlayer()


@pytest.fixture
def controller(player: FakePlayer) -> PlaybackController:
    return PlaybackController(player)


def test_play_opens_screen_and_starts_player(
    controller: PlaybackController, player: FakePlayer
) -> None:
    controller.play("file:///films/big-buck-bunny.mkv", "Big Buck Bunny", start=12.0)

    assert controller.active
    assert controller.title == "Big Buck Bunny"
    assert player.uri == "file:///films/big-buck-bunny.mkv"
    assert player.position == 12.0
    assert controller.errorMessage == ""


def test_time_properties_follow_player(controller: PlaybackController, player: FakePlayer) -> None:
    controller.play("file:///a.mkv", "A")
    player.simulate_progress(75, duration=300)

    assert controller.positionText == "1:15"
    assert controller.durationText == "5:00"
    assert controller.progress == pytest.approx(0.25)


def test_toggle_pause_and_seek(controller: PlaybackController, player: FakePlayer) -> None:
    controller.play("file:///a.mkv", "A")
    player.simulate_progress(100, duration=300)

    controller.togglePause()
    assert controller.paused
    controller.togglePause()
    assert not controller.paused

    controller.seekBy(30)
    assert player.position == 130
    controller.seekBy(-500)
    assert player.position == 0


def test_close_stops_player(controller: PlaybackController, player: FakePlayer) -> None:
    controller.play("file:///a.mkv", "A")
    controller.close()

    assert not controller.active
    assert player.calls[-1] == "stop"


def test_end_of_media_closes_screen(controller: PlaybackController, player: FakePlayer) -> None:
    controller.play("file:///a.mkv", "A")
    player.simulate_end()

    assert not controller.active


def test_error_keeps_screen_open_with_message(
    controller: PlaybackController, player: FakePlayer
) -> None:
    controller.play("file:///a.mkv", "A")
    player.simulate_error("format non reconnu")

    assert controller.active
    assert "format non reconnu" in controller.errorMessage

    controller.close()
    assert not controller.active
    assert "stop" not in player.calls  # le lecteur est déjà arrêté


def test_new_playback_clears_previous_error(
    controller: PlaybackController, player: FakePlayer
) -> None:
    controller.play("file:///a.mkv", "A")
    player.simulate_error("format non reconnu")
    controller.close()

    controller.play("file:///b.mkv", "B")
    assert controller.errorMessage == ""


def test_without_player_shows_error() -> None:
    controller = PlaybackController(None)
    controller.play("file:///a.mkv", "A")

    assert controller.active
    assert controller.errorMessage == PLAYER_UNAVAILABLE
    controller.togglePause()
    controller.seekBy(10)
    controller.close()
    assert not controller.active
