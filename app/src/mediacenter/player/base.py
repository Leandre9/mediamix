"""Interface de lecture indépendante du moteur (voir ADR 002).

Le reste de l'application ne connaît que ``Player`` : l'implémentation libmpv
(``MpvPlayer``) peut être remplacée par un autre moteur, et les tests utilisent
``FakePlayer``. Tous les signaux sont émis sur le thread principal.
"""

from enum import StrEnum

from PySide6.QtCore import QObject, Signal

MAX_VOLUME = 100


class PlaybackState(StrEnum):
    """État du lecteur."""

    STOPPED = "stopped"
    PLAYING = "playing"
    PAUSED = "paused"


def clamp_volume(volume: int) -> int:
    """Ramène un volume dans l'intervalle 0–100."""
    return max(0, min(MAX_VOLUME, volume))


class Player(QObject):
    """Lecteur multimédia piloté par les services (interface de salon et API de contrôle).

    Les positions et durées sont en secondes. ``position`` et ``duration`` valent
    ``None`` tant qu'aucun média n'est chargé ou que l'information est inconnue.
    """

    state_changed = Signal(str)
    """Nouvel état (valeur de ``PlaybackState``)."""
    position_changed = Signal(float)
    duration_changed = Signal(float)
    volume_changed = Signal(int)
    playback_finished = Signal()
    """Fin du média atteinte (pas émis après ``stop``)."""
    error_occurred = Signal(str)
    """Le média n'a pas pu être lu ; le lecteur repasse à l'arrêt."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._state = PlaybackState.STOPPED
        self._position: float | None = None
        self._duration: float | None = None
        self._volume = MAX_VOLUME

    # --- Commandes, à implémenter par chaque moteur -----------------------------------

    def play(self, uri: str, start: float = 0.0) -> None:
        """Charge ``uri`` (chemin local ou URL) et lance la lecture à ``start`` secondes."""
        raise NotImplementedError

    def pause(self) -> None:
        """Met en pause (sans effet à l'arrêt)."""
        raise NotImplementedError

    def resume(self) -> None:
        """Reprend après une pause (sans effet à l'arrêt)."""
        raise NotImplementedError

    def stop(self) -> None:
        """Arrête la lecture et décharge le média."""
        raise NotImplementedError

    def seek(self, position: float) -> None:
        """Va à ``position`` secondes depuis le début du média."""
        raise NotImplementedError

    def set_volume(self, volume: int) -> None:
        """Règle le volume, de 0 à 100 (les valeurs hors bornes sont ramenées dans l'intervalle)."""
        raise NotImplementedError

    # --- Commandes communes --------------------------------------------------------------

    def toggle_pause(self) -> None:
        """Bascule entre lecture et pause."""
        if self._state is PlaybackState.PLAYING:
            self.pause()
        elif self._state is PlaybackState.PAUSED:
            self.resume()

    def seek_relative(self, delta: float) -> None:
        """Avance de ``delta`` secondes (recule si négatif), sans sortir du média."""
        if self._position is None:
            return
        target = max(0.0, self._position + delta)
        if self._duration is not None:
            target = min(target, self._duration)
        self.seek(target)

    # --- État ------------------------------------------------------------------------------

    @property
    def state(self) -> PlaybackState:
        return self._state

    @property
    def position(self) -> float | None:
        return self._position

    @property
    def duration(self) -> float | None:
        return self._duration

    @property
    def volume(self) -> int:
        return self._volume

    # --- Mise à jour de l'état par les implémentations (thread principal uniquement) -------

    def _set_state(self, state: PlaybackState) -> None:
        if state is not self._state:
            self._state = state
            if state is PlaybackState.STOPPED:
                self._position = None
                self._duration = None
            self.state_changed.emit(state.value)

    def _set_position(self, position: float) -> None:
        if position != self._position:
            self._position = position
            self.position_changed.emit(position)

    def _set_duration(self, duration: float) -> None:
        if duration != self._duration:
            self._duration = duration
            self.duration_changed.emit(duration)

    def _set_volume(self, volume: int) -> None:
        volume = clamp_volume(volume)
        if volume != self._volume:
            self._volume = volume
            self.volume_changed.emit(volume)
