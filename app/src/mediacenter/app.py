"""Point d'entrée de MediaMix : application Qt avec boucle asyncio intégrée (qasync)."""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickWindow, QSGRendererInterface
from qasync import QEventLoop

from mediacenter.library import create_session_factory, open_database
from mediacenter.player import MpvPlayer
from mediacenter.services.movies import MovieService
from mediacenter.services.progress import ProgressService
from mediacenter.ui import MainWindow

log = logging.getLogger(__name__)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="mediacenter", description="MediaMix media center")
    parser.add_argument(
        "--play",
        metavar="FICHIER",
        type=Path,
        help="ouvre directement l'écran de lecture sur ce fichier vidéo",
    )
    args, _qt_args = parser.parse_known_args(argv)
    return args


def create_player() -> MpvPlayer | None:
    """Crée le lecteur libmpv, ou renvoie ``None`` si libmpv est introuvable."""
    try:
        return MpvPlayer()
    except (ImportError, OSError) as exc:
        log.error("libmpv indisponible, la lecture est désactivée : %s", exc)
        return None


def main() -> None:
    """Lance la fenêtre QML plein écran et fait tourner asyncio dans la boucle Qt."""
    args = parse_args(sys.argv[1:])
    QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.OpenGL)
    app = QGuiApplication(sys.argv)

    # Création ou mise à jour de la base avant l'ouverture de la fenêtre (rapide, hors boucle).
    engine = open_database()

    loop = QEventLoop(app)
    asyncio.set_event_loop(loop)

    quit_event = asyncio.Event()
    app.aboutToQuit.connect(quit_event.set)

    player = create_player()
    session_factory = create_session_factory(engine)
    window = MainWindow(
        player, MovieService(session_factory), progress=ProgressService(session_factory)
    )
    window.show()
    if args.play is not None:
        window.play(args.play.resolve().as_uri(), args.play.stem)

    with loop:
        loop.run_until_complete(quit_event.wait())

    # Ordre imposé par libmpv : la scène (et son contexte de rendu) avant le lecteur.
    window.dispose()
    if player is not None:
        player.shutdown()
    engine.dispose()
