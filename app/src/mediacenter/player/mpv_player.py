"""Implémentation de ``Player`` avec libmpv (via ``python-mpv``).

libmpv appelle nos fonctions depuis son propre thread d'événements. Ces appels sont
convertis en signaux Qt internes, connectés en file d'attente (``QueuedConnection``) :
l'état du lecteur n'est donc modifié, et les signaux publics émis, que sur le thread
principal.
"""

import ctypes.util
import locale
import logging
import os
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, Qt, Signal, Slot

from mediacenter.player.base import PlaybackState, Player, Track, TrackKind, clamp_volume
from mediacenter.player.subtitles import find_external_subtitles, subtitle_language

logger = logging.getLogger(__name__)

# Valeurs de l'API client de mpv (client.h), stables entre versions.
END_FILE_EVENT_ID = 7
FILE_LOADED_EVENT_ID = 8
END_FILE_REASON_EOF = 0
END_FILE_REASON_ERROR = 4

OBSERVED_PROPERTIES = ("time-pos", "duration", "pause", "volume", "track-list")

# Chemin explicite de libmpv, utilisé par l'AppImage qui embarque sa propre copie.
LIBMPV_ENV = "MEDIAMIX_LIBMPV"


def import_mpv() -> Any:
    """Importe ``python-mpv``, en chargeant libmpv depuis ``$MEDIAMIX_LIBMPV`` si défini.

    ``python-mpv`` cherche libmpv avec ``ctypes.util.find_library``, qui ne regarde que
    les bibliothèques du système : une libmpv embarquée n'y figure pas. Pendant l'import
    seulement, la recherche de « mpv » renvoie donc le chemin donné.
    """
    libmpv = os.environ.get(LIBMPV_ENV)
    if not libmpv:
        import mpv  # import tardif : charge libmpv, absente des environnements de test

        return mpv

    original = ctypes.util.find_library

    def find_library(name: str) -> str | None:
        return libmpv if name == "mpv" else original(name)

    ctypes.util.find_library = find_library
    try:
        import mpv
    finally:
        ctypes.util.find_library = original
    return mpv


def create_mpv() -> Any:
    """Crée une instance libmpv configurée pour un rendu dans la scène QML."""
    mpv = import_mpv()

    # libmpv exige LC_NUMERIC=C ; Qt peut l'avoir modifié à la création de l'application.
    locale.setlocale(locale.LC_NUMERIC, "C")
    return mpv.MPV(
        vo="libmpv",  # rendu fourni par MpvVideoItem, pas de fenêtre mpv
        idle="yes",
        keep_open="no",
        input_default_bindings=False,
        input_vo_keyboard=False,
        osc=False,
        ytdl=False,
        hwdec="auto-safe",
        sub_auto="no",  # les .srt voisins sont chargés par MpvPlayer (voir subtitles.py)
    )


class MpvPlayer(Player):
    """Lecteur libmpv. ``mpv_factory`` permet d'injecter un faux libmpv dans les tests."""

    # Signaux internes émis depuis le thread de libmpv.
    _mpv_property = Signal(str, object)
    _mpv_end_file = Signal(int, int)
    _mpv_file_loaded = Signal()

    def __init__(
        self, parent: QObject | None = None, mpv_factory: Callable[[], Any] = create_mpv
    ) -> None:
        super().__init__(parent)
        self._mpv: Any = mpv_factory()
        # Une surface vidéo est attachée mais son contexte de rendu n'existe pas encore :
        # libmpv refuserait la vidéo (« vo » non initialisé), on diffère donc la lecture.
        self._waiting_for_video_output = False
        self._pending_play: tuple[str, float] | None = None
        queued = Qt.ConnectionType.QueuedConnection
        self._mpv_property.connect(self._on_mpv_property, queued)
        self._mpv_end_file.connect(self._on_mpv_end_file, queued)
        self._mpv_file_loaded.connect(self._on_mpv_file_loaded, queued)
        for name in OBSERVED_PROPERTIES:
            self._mpv.observe_property(name, self._forward_property)
        self._mpv.register_event_callback(self._forward_event)
        self._mpv.volume = self.volume

    @property
    def mpv(self) -> Any:
        """Instance libmpv, utilisée par ``MpvVideoItem`` pour le rendu."""
        return self._mpv

    # --- Commandes -------------------------------------------------------------------------

    def play(self, uri: str, start: float = 0.0) -> None:
        if self._waiting_for_video_output:
            self._pending_play = (uri, start)
        else:
            self._load(uri, start)
        self._set_state(PlaybackState.PLAYING)

    def _load(self, uri: str, start: float) -> None:
        self._mpv.loadfile(uri, start=f"{start:.3f}")
        self._mpv.pause = False

    def wait_for_video_output(self) -> None:
        """Appelé par ``MpvVideoItem`` : la lecture attendra que son rendu soit prêt."""
        self._waiting_for_video_output = True

    @Slot()
    def video_output_ready(self) -> None:
        """Le contexte de rendu existe : lance la lecture demandée entre-temps, s'il y en a une."""
        self._waiting_for_video_output = False
        if self._pending_play is not None and self.state is not PlaybackState.STOPPED:
            uri, start = self._pending_play
            self._load(uri, start)
            if self.state is PlaybackState.PAUSED:
                self._mpv.pause = True
        self._pending_play = None

    def pause(self) -> None:
        if self.state is PlaybackState.PLAYING:
            self._mpv.pause = True
            self._set_state(PlaybackState.PAUSED)

    def resume(self) -> None:
        if self.state is PlaybackState.PAUSED:
            self._mpv.pause = False
            self._set_state(PlaybackState.PLAYING)

    def stop(self) -> None:
        self._pending_play = None
        if self.state is not PlaybackState.STOPPED:
            self._mpv.stop()
            self._set_state(PlaybackState.STOPPED)

    def seek(self, position: float) -> None:
        if self.state is not PlaybackState.STOPPED:
            self._mpv.seek(max(0.0, position), reference="absolute")

    def set_volume(self, volume: int) -> None:
        volume = clamp_volume(volume)
        self._mpv.volume = volume
        self._set_volume(volume)

    def shutdown(self) -> None:
        """Libère libmpv. À appeler à la fermeture de l'application, après la fermeture des
        fenêtres qui affichent la vidéo (libmpv exige que le contexte de rendu soit libéré)."""
        self._mpv.terminate()

    # --- Thread de libmpv : on ne fait que relayer -----------------------------------------

    def _forward_property(self, name: str, value: object) -> None:
        self._mpv_property.emit(name, value)

    def _forward_event(self, event: Any) -> None:
        if event.event_id.value == END_FILE_EVENT_ID:
            data = event.data
            self._mpv_end_file.emit(int(data.reason), int(data.error))
        elif event.event_id.value == FILE_LOADED_EVENT_ID:
            self._mpv_file_loaded.emit()

    # --- Thread principal ------------------------------------------------------------------

    @Slot(str, object)
    def _on_mpv_property(self, name: str, value: object) -> None:
        if name == "volume" and isinstance(value, int | float):
            self._set_volume(round(value))
            return
        if name == "track-list":
            self._set_tracks(() if self.state is PlaybackState.STOPPED else parse_track_list(value))
            return
        # Après un arrêt, des valeurs de l'ancien média peuvent encore arriver : on les ignore.
        if self.state is PlaybackState.STOPPED:
            return
        if name == "time-pos" and isinstance(value, int | float):
            self._set_position(float(value))
        elif name == "duration" and isinstance(value, int | float):
            self._set_duration(float(value))
        elif name == "pause" and isinstance(value, bool):
            self._set_state(PlaybackState.PAUSED if value else PlaybackState.PLAYING)

    @Slot(int, int)
    def _on_mpv_end_file(self, reason: int, error: int) -> None:
        # Les autres raisons (arrêt, remplacement par un nouveau média) sont déjà gérées par
        # stop() et play().
        if reason == END_FILE_REASON_EOF:
            self._set_state(PlaybackState.STOPPED)
            self.playback_finished.emit()
        elif reason == END_FILE_REASON_ERROR:
            self._set_state(PlaybackState.STOPPED)
            self.error_occurred.emit(f"Lecture impossible (code libmpv {error})")

    # --- Pistes audio et sous-titres -------------------------------------------------------

    def select_audio_track(self, track_id: int) -> None:
        if any(track.id == track_id for track in self.audio_tracks):
            self._mpv.aid = track_id

    def select_subtitle_track(self, track_id: int | None) -> None:
        if track_id is None:
            self._mpv.sid = "no"
        elif any(track.id == track_id for track in self.subtitle_tracks):
            self._mpv.sid = track_id

    def add_subtitle_file(self, path: str) -> None:
        if self.state is not PlaybackState.STOPPED:
            self._add_subtitle(path, select=True)

    def _add_subtitle(self, path: str, select: bool, language: str | None = None) -> None:
        # Commande asynchrone : libmpv lit le fichier sans bloquer le thread principal. La
        # nouvelle piste arrive ensuite par l'observation de « track-list ».
        def done(error: object, _result: object) -> None:
            if error:
                logger.warning("Sous-titres illisibles : %s (%s)", path, error)

        # Titre vide : le nom du fichier n'est pas affiché comme titre de la piste.
        flags = "select" if select else "auto"
        self._mpv.command_async("sub-add", path, flags, "", language or "", callback=done)

    @Slot()
    def _on_mpv_file_loaded(self) -> None:
        if self.state is PlaybackState.STOPPED:
            return
        uri = self._mpv.path
        if not isinstance(uri, str):
            return
        # Le premier fichier (nom exact de la vidéo) est affiché : s'il a été déposé à côté
        # du film, c'est qu'on veut ces sous-titres.
        for index, path in enumerate(find_external_subtitles(uri)):
            self._add_subtitle(path, select=index == 0, language=subtitle_language(path, uri))


def parse_track_list(value: object) -> list[Track]:
    """Convertit la propriété ``track-list`` de libmpv en pistes audio et sous-titres.

    Les pistes vidéo et les entrées mal formées sont ignorées.
    """
    if not isinstance(value, list):
        return []
    kinds = {"audio": TrackKind.AUDIO, "sub": TrackKind.SUBTITLE}
    tracks = []
    for entry in value:
        if not isinstance(entry, dict):
            continue
        kind = kinds.get(entry.get("type", ""))
        track_id = entry.get("id")
        if kind is None or not isinstance(track_id, int):
            continue
        tracks.append(
            Track(
                id=track_id,
                kind=kind,
                language=_text(entry.get("lang")),
                title=_text(entry.get("title")),
                codec=_text(entry.get("codec")),
                selected=entry.get("selected") is True,
                external=entry.get("external") is True,
            )
        )
    return tracks


def _text(value: object) -> str | None:
    return value if isinstance(value, str) and value else None
