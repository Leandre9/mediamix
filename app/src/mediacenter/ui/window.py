"""Fenêtre principale de l'interface de salon."""

import gc
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QWindow
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow

from mediacenter.player import MpvPlayer, Player
from mediacenter.player.video_item import MpvVideoItem
from mediacenter.services.movies import MovieService
from mediacenter.services.progress import ProgressService
from mediacenter.ui.movies import MovieLibraryController
from mediacenter.ui.playback import PlaybackController, Scheduler

MAIN_QML = Path(__file__).parent / "qml" / "main.qml"


class MainWindow:
    """Charge main.qml, relie le lecteur à l'écran de lecture et garde une référence vers la
    fenêtre.

    Sans lecteur (libmpv absente), l'interface s'ouvre quand même et l'écran de lecture
    affiche un message d'erreur.
    """

    def __init__(
        self,
        player: Player | None = None,
        movies: MovieService | None = None,
        schedule: Scheduler | None = None,
        progress: ProgressService | None = None,
    ) -> None:
        self.player = player
        if schedule is None:
            self.playback = PlaybackController(player, progress)
            self.library = MovieLibraryController(movies, self.playback)
        else:
            self.playback = PlaybackController(player, progress, schedule)
            self.library = MovieLibraryController(movies, self.playback, schedule)
        video_enabled = isinstance(player, MpvPlayer)

        self.engine = QQmlApplicationEngine()
        self.engine.setInitialProperties(
            {"playback": self.playback, "library": self.library, "videoEnabled": video_enabled}
        )
        self.engine.load(QUrl.fromLocalFile(str(MAIN_QML)))
        roots = self.engine.rootObjects()
        if not roots or not isinstance(roots[0], QQuickWindow):
            raise RuntimeError(f"Impossible de charger la fenêtre QML : {MAIN_QML}")
        self.window: QQuickWindow = roots[0]

        if isinstance(player, MpvPlayer):
            video = self.window.findChild(MpvVideoItem, "video")
            if video is None:
                raise RuntimeError("Surface vidéo introuvable dans la scène QML")
            video.set_player(player)

    def show(self) -> None:
        """Affiche la fenêtre en plein écran."""
        self.window.setVisibility(QWindow.Visibility.FullScreen)

    def play(self, uri: str, title: str, start: float = 0.0) -> None:
        """Ouvre l'écran de lecture sur ``uri``."""
        self.playback.play(uri, title, start)

    def dispose(self) -> None:
        """Ferme la fenêtre et détruit la scène QML.

        À appeler avant ``MpvPlayer.shutdown()`` : la destruction de la scène libère le
        contexte de rendu de libmpv, ce que libmpv exige avant sa propre fermeture.
        """
        self.window.close()
        del self.window
        del self.engine
        gc.collect()
