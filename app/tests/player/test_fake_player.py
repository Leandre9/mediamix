from pytestqt.qtbot import QtBot

from mediacenter.player import FakePlayer, PlaybackState


def test_play_pause_resume_stop(qtbot: QtBot) -> None:
    player = FakePlayer()
    with qtbot.waitSignal(player.state_changed) as blocker:
        player.play("/media/Sintel.2010.mkv", start=12.0)
    assert blocker.args == ["playing"]
    assert player.position == 12.0

    player.toggle_pause()
    assert player.state is PlaybackState.PAUSED
    player.toggle_pause()
    assert player.state is PlaybackState.PLAYING

    player.stop()
    assert player.state is PlaybackState.STOPPED
    assert player.position is None
    assert player.duration is None


def test_toggle_pause_does_nothing_when_stopped() -> None:
    player = FakePlayer()
    player.toggle_pause()
    assert player.state is PlaybackState.STOPPED
    assert player.calls == []


def test_seek_relative_stays_within_the_media() -> None:
    player = FakePlayer()
    player.play("film.mkv")
    player.simulate_progress(position=50.0, duration=60.0)

    player.seek_relative(30.0)
    assert player.position == 60.0
    player.seek_relative(-100.0)
    assert player.position == 0.0


def test_seek_relative_without_position_is_ignored() -> None:
    player = FakePlayer()
    player.seek_relative(10.0)
    assert "seek" not in player.calls


def test_volume_is_clamped(qtbot: QtBot) -> None:
    player = FakePlayer()
    with qtbot.waitSignal(player.volume_changed) as blocker:
        player.set_volume(-5)
    assert blocker.args == [0]
    player.set_volume(150)
    assert player.volume == 100


def test_signals_are_not_repeated_for_identical_values(qtbot: QtBot) -> None:
    player = FakePlayer()
    player.play("film.mkv")
    with qtbot.assertNotEmitted(player.state_changed):
        player.resume()  # déjà en lecture
    with qtbot.assertNotEmitted(player.position_changed):
        player.seek(0.0)  # déjà à 0


def test_end_and_error_signals(qtbot: QtBot) -> None:
    player = FakePlayer()
    player.play("film.mkv")
    with qtbot.waitSignal(player.playback_finished):
        player.simulate_end()
    assert player.state is PlaybackState.STOPPED

    player.play("broken.mkv")
    with qtbot.waitSignal(player.error_occurred) as blocker:
        player.simulate_error("format inconnu")
    assert blocker.args == ["format inconnu"]
