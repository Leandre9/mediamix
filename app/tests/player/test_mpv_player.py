"""Tests de MpvPlayer avec un faux libmpv : ils tournent sans libmpv installée."""

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import pytest
from PySide6.QtCore import QThread
from pytestqt.qtbot import QtBot

from mediacenter.player import MpvPlayer, PlaybackState
from mediacenter.player.mpv_player import (
    END_FILE_EVENT_ID,
    END_FILE_REASON_EOF,
    END_FILE_REASON_ERROR,
)


@dataclass
class _EventId:
    value: int


@dataclass
class _EndFile:
    reason: int
    error: int = 0


@dataclass
class _Event:
    event_id: _EventId
    data: Any


@dataclass
class FakeMpv:
    """Imite la partie de l'API python-mpv utilisée par MpvPlayer."""

    pause: bool = False
    volume: float = 100.0
    commands: list[tuple[Any, ...]] = field(default_factory=list)
    observers: dict[str, Callable[[str, object], None]] = field(default_factory=dict)
    event_callbacks: list[Callable[[Any], None]] = field(default_factory=list)

    def observe_property(self, name: str, handler: Callable[[str, object], None]) -> None:
        self.observers[name] = handler

    def register_event_callback(self, callback: Callable[[Any], None]) -> None:
        self.event_callbacks.append(callback)

    def loadfile(self, uri: str, **options: str) -> None:
        self.commands.append(("loadfile", uri, options))

    def stop(self) -> None:
        self.commands.append(("stop",))

    def seek(self, position: float, reference: str) -> None:
        self.commands.append(("seek", position, reference))

    def terminate(self) -> None:
        self.commands.append(("terminate",))

    # Simulation, depuis un thread qui n'est pas celui de Qt, comme le vrai libmpv.
    def emit_property(self, name: str, value: object) -> None:
        self._in_thread(lambda: self.observers[name](name, value))

    def emit_end_file(self, reason: int, error: int = 0) -> None:
        event = _Event(_EventId(END_FILE_EVENT_ID), _EndFile(reason, error))
        self._in_thread(lambda: [callback(event) for callback in self.event_callbacks])

    @staticmethod
    def _in_thread(action: Callable[[], object]) -> None:
        thread = threading.Thread(target=action)
        thread.start()
        thread.join()


@pytest.fixture
def mpv() -> FakeMpv:
    return FakeMpv()


@pytest.fixture
def player(mpv: FakeMpv) -> MpvPlayer:
    return MpvPlayer(mpv_factory=lambda: mpv)


def test_observes_playback_properties(mpv: FakeMpv, player: MpvPlayer) -> None:
    assert {"time-pos", "duration", "pause", "volume"} <= mpv.observers.keys()


def test_play_loads_the_file_at_the_start_position(mpv: FakeMpv, player: MpvPlayer) -> None:
    player.play("/media/Sintel.2010.mkv", start=90.5)
    assert mpv.commands == [("loadfile", "/media/Sintel.2010.mkv", {"start": "90.500"})]
    assert mpv.pause is False
    assert player.state is PlaybackState.PLAYING


def test_pause_resume_and_stop(mpv: FakeMpv, player: MpvPlayer) -> None:
    player.play("film.mkv")
    player.pause()
    assert mpv.pause is True
    assert player.state is PlaybackState.PAUSED
    player.resume()
    assert mpv.pause is False
    player.stop()
    assert mpv.commands[-1] == ("stop",)
    assert player.state is PlaybackState.STOPPED


def test_commands_are_ignored_when_stopped(mpv: FakeMpv, player: MpvPlayer) -> None:
    player.pause()
    player.seek(10.0)
    player.stop()
    assert mpv.commands == []


def test_seek_is_absolute_and_never_negative(mpv: FakeMpv, player: MpvPlayer) -> None:
    player.play("film.mkv")
    player.seek(-3.0)
    assert mpv.commands[-1] == ("seek", 0.0, "absolute")


def test_volume_is_clamped_and_sent_to_mpv(mpv: FakeMpv, player: MpvPlayer) -> None:
    player.set_volume(140)
    assert mpv.volume == 100
    player.set_volume(30)
    assert mpv.volume == 30
    assert player.volume == 30


def test_mpv_events_reach_the_main_thread(qtbot: QtBot, mpv: FakeMpv, player: MpvPlayer) -> None:
    player.play("film.mkv")
    received_in: list[QThread | None] = []
    player.position_changed.connect(lambda _pos: received_in.append(QThread.currentThread()))

    with qtbot.waitSignal(player.position_changed) as blocker:
        mpv.emit_property("time-pos", 12.5)

    assert blocker.args == [12.5]
    assert player.position == 12.5
    assert received_in == [player.thread()]


def test_duration_and_external_pause_are_tracked(
    qtbot: QtBot, mpv: FakeMpv, player: MpvPlayer
) -> None:
    player.play("film.mkv")
    with qtbot.waitSignal(player.duration_changed):
        mpv.emit_property("duration", 888.0)
    assert player.duration == 888.0

    with qtbot.waitSignal(player.state_changed) as blocker:
        mpv.emit_property("pause", True)
    assert blocker.args == ["paused"]


def test_late_position_after_stop_is_ignored(qtbot: QtBot, mpv: FakeMpv, player: MpvPlayer) -> None:
    player.play("film.mkv")
    player.stop()
    with qtbot.assertNotEmitted(player.position_changed, wait=100):
        mpv.emit_property("time-pos", 42.0)
    assert player.position is None


def test_end_of_file_finishes_playback(qtbot: QtBot, mpv: FakeMpv, player: MpvPlayer) -> None:
    player.play("film.mkv")
    with qtbot.waitSignal(player.playback_finished):
        mpv.emit_end_file(END_FILE_REASON_EOF)
    assert player.state is PlaybackState.STOPPED


def test_unreadable_file_reports_an_error(qtbot: QtBot, mpv: FakeMpv, player: MpvPlayer) -> None:
    player.play("broken.mkv")
    with qtbot.waitSignal(player.error_occurred) as blocker:
        mpv.emit_end_file(END_FILE_REASON_ERROR, error=-13)
    assert "-13" in blocker.args[0]
    assert player.state is PlaybackState.STOPPED


def test_replacing_the_media_does_not_stop_playback(
    qtbot: QtBot, mpv: FakeMpv, player: MpvPlayer
) -> None:
    player.play("first.mkv")
    player.play("second.mkv")
    with qtbot.assertNotEmitted(player.state_changed, wait=100):
        mpv.emit_end_file(reason=2)  # fin du premier fichier, remplacé par le second
    assert player.state is PlaybackState.PLAYING


def test_shutdown_terminates_mpv(mpv: FakeMpv, player: MpvPlayer) -> None:
    player.shutdown()
    assert mpv.commands[-1] == ("terminate",)


def test_play_waits_for_the_video_output(mpv: FakeMpv, player: MpvPlayer) -> None:
    player.wait_for_video_output()
    player.play("film.mkv", start=5.0)
    assert mpv.commands == []
    assert player.state is PlaybackState.PLAYING

    player.video_output_ready()
    assert mpv.commands == [("loadfile", "film.mkv", {"start": "5.000"})]


def test_pending_play_is_dropped_on_stop(mpv: FakeMpv, player: MpvPlayer) -> None:
    player.wait_for_video_output()
    player.play("film.mkv")
    player.stop()
    player.video_output_ready()
    assert not [command for command in mpv.commands if command[0] == "loadfile"]


def test_pause_before_video_output_is_kept(mpv: FakeMpv, player: MpvPlayer) -> None:
    player.wait_for_video_output()
    player.play("film.mkv")
    player.pause()
    player.video_output_ready()
    assert mpv.commands[0][0] == "loadfile"
    assert mpv.pause is True
