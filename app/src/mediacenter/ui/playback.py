"""Contrôleur de l'écran de lecture : expose l'état d'un ``Player`` à la scène QML.

Pendant la lecture d'un média de la médiathèque, la position est sauvegardée en base
régulièrement, à l'arrêt et en fin de média (reprise de lecture, média « vu »).
"""

import asyncio
import logging
from collections.abc import Callable, Coroutine
from typing import Any

from PySide6.QtCore import Property, QObject, Signal, Slot

from mediacenter.player import PlaybackState, Player
from mediacenter.services.progress import ProgressService
from mediacenter.ui.tracks import SUBTITLES_OFF_ID, subtitle_choices, track_choices

log = logging.getLogger(__name__)

Scheduler = Callable[[Coroutine[Any, Any, None]], object]

# Intervalle entre deux sauvegardes de la position pendant la lecture.
SAVE_EVERY_S = 10.0

PLAYER_UNAVAILABLE = (
    "Le moteur de lecture (libmpv) est introuvable. Installez libmpv puis relancez MediaMix."
)


def format_time(seconds: float | None) -> str:
    """Formate une durée pour l'affichage : ``m:ss``, ou ``h:mm:ss`` à partir d'une heure."""
    if seconds is None:
        return "--:--"
    total = max(0, int(seconds))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


class PlaybackController(QObject):
    """Pont entre le lecteur et l'écran de lecture.

    L'écran est affiché tant que ``active`` est vrai : il s'ouvre avec :meth:`play` et se
    ferme à la fin du média ou avec :meth:`close` (touche Retour).
    """

    activeChanged = Signal()  # noqa: N815 (nom imposé par la convention QML)
    titleChanged = Signal()  # noqa: N815
    stateChanged = Signal()  # noqa: N815
    timeChanged = Signal()  # noqa: N815
    errorChanged = Signal()  # noqa: N815

    def __init__(
        self,
        player: Player | None,
        progress: ProgressService | None = None,
        schedule: Scheduler = asyncio.ensure_future,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._player = player
        self._progress = progress
        self._schedule = schedule
        self._active = False
        self._title = ""
        self._error = ""
        # Média de la médiathèque en cours de lecture (None pour un fichier ouvert avec --play).
        self._media_id: int | None = None
        self._saved_at: float | None = None
        # Dernière durée connue : le lecteur l'oublie dès que le média se termine.
        self._duration: float | None = None
        if player is not None:
            player.state_changed.connect(lambda _state: self.stateChanged.emit())
            player.position_changed.connect(self._on_position)
            player.duration_changed.connect(self._on_duration)
            player.playback_finished.connect(self._on_finished)
            player.error_occurred.connect(self._on_error)
            player.tracks_changed.connect(self.tracksChanged)

    @property
    def player(self) -> Player | None:
        return self._player

    # --- Commandes -------------------------------------------------------------------------

    def play(self, uri: str, title: str, start: float = 0.0, media_id: int | None = None) -> None:
        """Ouvre l'écran de lecture et lance ``uri`` à partir de ``start`` secondes.

        Avec ``media_id``, la position de lecture est sauvegardée pour ce média.
        """
        self._save_now()
        self._media_id = media_id
        self._saved_at = start
        self._duration = None
        self._set_title(title)
        self._set_error("")
        self._set_active(True)
        if self._player is None:
            self._set_error(PLAYER_UNAVAILABLE)
            return
        self._player.play(uri, start)

    @Slot()
    def togglePause(self) -> None:  # noqa: N802
        if self._player is not None:
            self._player.toggle_pause()

    @Slot(float)
    def seekBy(self, delta: float) -> None:  # noqa: N802
        if self._player is not None:
            self._player.seek_relative(delta)

    @Slot()
    def close(self) -> None:
        """Arrête la lecture et ferme l'écran, en gardant la position pour la reprise."""
        self._save_now()
        self._media_id = None
        if self._player is not None and self._player.state is not PlaybackState.STOPPED:
            self._player.stop()
        self._set_active(False)

    # --- Propriétés lues par la scène QML ---------------------------------------------------

    def _get_active(self) -> bool:
        return self._active

    def _get_title(self) -> str:
        return self._title

    def _get_paused(self) -> bool:
        return self._player is not None and self._player.state is PlaybackState.PAUSED

    def _get_position_text(self) -> str:
        return format_time(self._player.position if self._player else None)

    def _get_duration_text(self) -> str:
        return format_time(self._player.duration if self._player else None)

    def _get_progress(self) -> float:
        if self._player is None or not self._player.duration or self._player.position is None:
            return 0.0
        return min(1.0, max(0.0, self._player.position / self._player.duration))

    def _get_error(self) -> str:
        return self._error

    active = Property(bool, _get_active, notify=activeChanged)
    title = Property(str, _get_title, notify=titleChanged)
    paused = Property(bool, _get_paused, notify=stateChanged)
    positionText = Property(str, _get_position_text, notify=timeChanged)  # noqa: N815
    durationText = Property(str, _get_duration_text, notify=timeChanged)  # noqa: N815
    progress = Property(float, _get_progress, notify=timeChanged)
    errorMessage = Property(str, _get_error, notify=errorChanged)  # noqa: N815

    # --- Interne ---------------------------------------------------------------------------

    def _set_active(self, active: bool) -> None:
        if active != self._active:
            self._active = active
            self.activeChanged.emit()

    def _set_title(self, title: str) -> None:
        if title != self._title:
            self._title = title
            self.titleChanged.emit()

    def _set_error(self, message: str) -> None:
        if message != self._error:
            self._error = message
            self.errorChanged.emit()

    @Slot(float)
    def _on_position(self, position: float) -> None:
        self.timeChanged.emit()
        if self._saved_at is None or abs(position - self._saved_at) >= SAVE_EVERY_S:
            self._save(position)

    @Slot(float)
    def _on_duration(self, duration: float) -> None:
        if duration:
            self._duration = duration
        self.timeChanged.emit()

    @Slot()
    def _on_finished(self) -> None:
        # Média lu jusqu'au bout : la position finale le marque « vu ».
        if self._duration:
            self._save(self._duration)
        self._media_id = None
        self._set_active(False)

    def _save_now(self) -> None:
        """Sauvegarde la position courante du média en cours, s'il y en a un."""
        if self._player is not None and self._player.position is not None:
            self._save(self._player.position)

    def _save(self, position: float) -> None:
        if self._progress is None or self._media_id is None or self._player is None:
            return
        self._saved_at = position
        duration = self._player.duration or self._duration
        self._schedule(self._store(self._progress, self._media_id, position, duration))

    async def _store(
        self, progress: ProgressService, media_id: int, position: float, duration: float | None
    ) -> None:
        try:
            await progress.save_position(media_id, position, duration)
        except Exception:  # base indisponible : la lecture continue, la reprise est perdue
            log.exception("Sauvegarde de la position de lecture impossible")

    @Slot(str)
    def _on_error(self, message: str) -> None:
        # L'écran reste ouvert pour que le message soit lu ; Retour le ferme.
        self._set_error(f"Lecture impossible : {message}")

    # --- Pistes audio et sous-titres -------------------------------------------------------

    tracksChanged = Signal()  # noqa: N815

    @Slot(int)
    def selectAudioTrack(self, track_id: int) -> None:  # noqa: N802
        if self._player is not None:
            self._player.select_audio_track(track_id)

    @Slot(int)
    def selectSubtitleTrack(self, track_id: int) -> None:  # noqa: N802
        """Affiche le sous-titre ``track_id`` ; ``SUBTITLES_OFF_ID`` masque les sous-titres."""
        if self._player is not None:
            self._player.select_subtitle_track(None if track_id == SUBTITLES_OFF_ID else track_id)

    def _get_audio_tracks(self) -> list[dict[str, Any]]:
        return track_choices(self._player.audio_tracks) if self._player else []

    def _get_subtitle_tracks(self) -> list[dict[str, Any]]:
        return subtitle_choices(self._player.subtitle_tracks if self._player else [])

    audioTracks = Property(list, _get_audio_tracks, notify=tracksChanged)  # noqa: N815
    subtitleTracks = Property(list, _get_subtitle_tracks, notify=tracksChanged)  # noqa: N815
