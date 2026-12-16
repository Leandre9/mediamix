"""Faux lecteur, sans moteur multimédia : pour les tests et le développement de l'interface."""

from dataclasses import replace

from PySide6.QtCore import QObject

from mediacenter.player.base import PlaybackState, Player, Track, TrackKind, clamp_volume


class FakePlayer(Player):
    """Lecteur qui enregistre les commandes reçues et dont on simule la progression."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.uri: str | None = None
        self.calls: list[str] = []

    def play(self, uri: str, start: float = 0.0) -> None:
        self.calls.append("play")
        self.uri = uri
        self._set_state(PlaybackState.PLAYING)
        self._set_position(start)

    def pause(self) -> None:
        self.calls.append("pause")
        if self.state is PlaybackState.PLAYING:
            self._set_state(PlaybackState.PAUSED)

    def resume(self) -> None:
        self.calls.append("resume")
        if self.state is PlaybackState.PAUSED:
            self._set_state(PlaybackState.PLAYING)

    def stop(self) -> None:
        self.calls.append("stop")
        self.uri = None
        self._set_state(PlaybackState.STOPPED)

    def seek(self, position: float) -> None:
        self.calls.append("seek")
        if self.state is not PlaybackState.STOPPED:
            self._set_position(position)

    def set_volume(self, volume: int) -> None:
        self.calls.append("set_volume")
        self._set_volume(clamp_volume(volume))

    # --- Simulation ------------------------------------------------------------------------

    def simulate_progress(self, position: float, duration: float | None = None) -> None:
        """Simule l'avancement de la lecture."""
        if duration is not None:
            self._set_duration(duration)
        self._set_position(position)

    def simulate_end(self) -> None:
        """Simule la fin du média."""
        self.uri = None
        self._set_state(PlaybackState.STOPPED)
        self.playback_finished.emit()

    def simulate_error(self, message: str) -> None:
        """Simule un média illisible."""
        self.uri = None
        self._set_state(PlaybackState.STOPPED)
        self.error_occurred.emit(message)

    # --- Pistes audio et sous-titres -------------------------------------------------------

    def select_audio_track(self, track_id: int) -> None:
        self.calls.append("select_audio_track")
        self._select(TrackKind.AUDIO, track_id)

    def select_subtitle_track(self, track_id: int | None) -> None:
        self.calls.append("select_subtitle_track")
        self._select(TrackKind.SUBTITLE, track_id)

    def add_subtitle_file(self, path: str) -> None:
        self.calls.append("add_subtitle_file")
        if self.state is PlaybackState.STOPPED:
            return
        new_id = max((t.id for t in self.subtitle_tracks), default=0) + 1
        self._set_tracks(
            [*self._tracks, Track(new_id, TrackKind.SUBTITLE, title=path, external=True)]
        )
        self._select(TrackKind.SUBTITLE, new_id)

    def simulate_tracks(self, tracks: list[Track]) -> None:
        """Simule les pistes du média chargé."""
        self._set_tracks(tracks)

    def _select(self, kind: TrackKind, track_id: int | None) -> None:
        tracks = [t for t in self._tracks if t.kind is kind]
        if track_id is not None and all(t.id != track_id for t in tracks):
            return
        self._set_tracks(
            replace(t, selected=t.id == track_id) if t.kind is kind else t for t in self._tracks
        )
