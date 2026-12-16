"""Pistes audio et sous-titres : MpvPlayer avec un faux libmpv, et FakePlayer."""

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from pytestqt.qtbot import QtBot

from mediacenter.player import FakePlayer, MpvPlayer, Track, TrackKind
from mediacenter.player.mpv_player import FILE_LOADED_EVENT_ID, parse_track_list

TRACK_LIST = [
    {"id": 1, "type": "video", "codec": "h264", "selected": True},
    {"id": 1, "type": "audio", "lang": "eng", "codec": "aac", "selected": True},
    {"id": 2, "type": "audio", "lang": "fre", "title": "Doublage", "codec": "ac3"},
    {"id": 1, "type": "sub", "lang": "fre", "codec": "subrip", "selected": False},
    {"id": 2, "type": "sub", "lang": "en", "codec": "subrip", "external": True},
]


@dataclass
class _EventId:
    value: int


@dataclass
class _Event:
    event_id: _EventId
    data: Any = None


@dataclass
class TrackMpv:
    """Partie de l'API python-mpv utilisée pour les pistes."""

    pause: bool = False
    volume: float = 100.0
    aid: object = None
    sid: object = None
    path: str | None = None
    commands: list[tuple[Any, ...]] = field(default_factory=list)
    observers: dict[str, Callable[[str, object], None]] = field(default_factory=dict)
    event_callbacks: list[Callable[[Any], None]] = field(default_factory=list)

    def observe_property(self, name: str, handler: Callable[[str, object], None]) -> None:
        self.observers[name] = handler

    def register_event_callback(self, callback: Callable[[Any], None]) -> None:
        self.event_callbacks.append(callback)

    def loadfile(self, uri: str, **options: str) -> None:
        self.path = uri
        self.commands.append(("loadfile", uri))

    def stop(self) -> None:
        self.commands.append(("stop",))

    def command_async(self, *args: Any, callback: Callable[[object, object], None]) -> None:
        self.commands.append(args)
        callback(None, None)

    # Simulation depuis un autre thread, comme le vrai libmpv.
    def emit_property(self, name: str, value: object) -> None:
        self._in_thread(lambda: self.observers[name](name, value))

    def emit_file_loaded(self) -> None:
        event = _Event(_EventId(FILE_LOADED_EVENT_ID))
        self._in_thread(lambda: [callback(event) for callback in self.event_callbacks])

    @staticmethod
    def _in_thread(action: Callable[[], object]) -> None:
        thread = threading.Thread(target=action)
        thread.start()
        thread.join()


@pytest.fixture
def mpv() -> TrackMpv:
    return TrackMpv()


@pytest.fixture
def player(mpv: TrackMpv) -> MpvPlayer:
    return MpvPlayer(mpv_factory=lambda: mpv)


def load_tracks(qtbot: QtBot, mpv: TrackMpv, player: MpvPlayer) -> None:
    player.play("/films/film.mkv")
    with qtbot.waitSignal(player.tracks_changed):
        mpv.emit_property("track-list", TRACK_LIST)


def test_parse_track_list_keeps_audio_and_subtitles() -> None:
    tracks = parse_track_list(TRACK_LIST)

    assert tracks == [
        Track(1, TrackKind.AUDIO, language="eng", codec="aac", selected=True),
        Track(2, TrackKind.AUDIO, language="fre", title="Doublage", codec="ac3"),
        Track(1, TrackKind.SUBTITLE, language="fre", codec="subrip"),
        Track(2, TrackKind.SUBTITLE, language="en", codec="subrip", external=True),
    ]


def test_parse_track_list_skips_malformed_entries() -> None:
    value = [None, {"type": "audio"}, {"id": "3", "type": "sub"}, {"id": 4, "type": "data"}]
    assert parse_track_list(value) == []
    assert parse_track_list(None) == []


def test_track_list_is_observed_and_split_by_kind(
    qtbot: QtBot, mpv: TrackMpv, player: MpvPlayer
) -> None:
    assert "track-list" in mpv.observers
    load_tracks(qtbot, mpv, player)

    assert [t.id for t in player.audio_tracks] == [1, 2]
    assert [t.language for t in player.subtitle_tracks] == ["fre", "en"]


def test_select_audio_track(qtbot: QtBot, mpv: TrackMpv, player: MpvPlayer) -> None:
    load_tracks(qtbot, mpv, player)

    player.select_audio_track(2)
    assert mpv.aid == 2

    player.select_audio_track(9)  # piste inconnue : ignorée
    assert mpv.aid == 2


def test_select_and_disable_subtitles(qtbot: QtBot, mpv: TrackMpv, player: MpvPlayer) -> None:
    load_tracks(qtbot, mpv, player)

    player.select_subtitle_track(1)
    assert mpv.sid == 1
    player.select_subtitle_track(None)
    assert mpv.sid == "no"


def test_add_subtitle_file_is_asynchronous_and_selected(mpv: TrackMpv, player: MpvPlayer) -> None:
    player.add_subtitle_file("/films/autre.srt")
    assert mpv.commands == []  # rien à l'arrêt

    player.play("/films/film.mkv")
    player.add_subtitle_file("/films/autre.srt")
    assert mpv.commands[-1] == ("sub-add", "/films/autre.srt", "select", "", "")


def test_neighbour_srt_files_are_loaded_with_the_media(
    qtbot: QtBot, tmp_path: Path, mpv: TrackMpv, player: MpvPlayer
) -> None:
    for name in ("Film.mkv", "Film.srt", "Film.fr.srt", "Autre.srt"):
        (tmp_path / name).write_text("")
    player.play(str(tmp_path / "Film.mkv"))

    mpv.emit_file_loaded()
    qtbot.waitUntil(lambda: len(mpv.commands) == 3)

    assert mpv.commands[1:] == [
        ("sub-add", str(tmp_path / "Film.srt"), "select", "", ""),
        ("sub-add", str(tmp_path / "Film.fr.srt"), "auto", "", "fr"),
    ]


def test_tracks_are_cleared_on_stop(qtbot: QtBot, mpv: TrackMpv, player: MpvPlayer) -> None:
    load_tracks(qtbot, mpv, player)

    with qtbot.waitSignal(player.tracks_changed):
        player.stop()
    assert player.audio_tracks == []

    with qtbot.assertNotEmitted(player.tracks_changed, wait=100):
        mpv.emit_property("track-list", TRACK_LIST)  # valeur tardive de l'ancien média
    assert player.subtitle_tracks == []


def test_fake_player_selection() -> None:
    player = FakePlayer()
    player.play("film.mkv")
    player.simulate_tracks(parse_track_list(TRACK_LIST))

    player.select_audio_track(2)
    assert [t.selected for t in player.audio_tracks] == [False, True]

    player.select_subtitle_track(1)
    player.select_subtitle_track(None)
    assert not any(t.selected for t in player.subtitle_tracks)

    player.add_subtitle_file("/films/film.srt")
    assert player.subtitle_tracks[-1].selected and player.subtitle_tracks[-1].external
