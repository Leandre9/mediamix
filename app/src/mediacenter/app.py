"""Point d'entrée de MediaMix : application Qt avec boucle asyncio intégrée (qasync)."""

import argparse
import asyncio
import logging
import sys
from collections.abc import Callable
from pathlib import Path

from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickWindow, QSGRendererInterface
from qasync import QEventLoop

from mediacenter.library import create_session_factory, open_database
from mediacenter.library.errors import LibraryError, SourceAlreadyExistsError
from mediacenter.library.models import ContentType
from mediacenter.player import MpvPlayer
from mediacenter.services import LibraryService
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
    for content_type, flag, label in (
        (ContentType.MOVIES, "--add-movies", "films"),
        (ContentType.SHOWS, "--add-shows", "séries"),
        (ContentType.MUSIC, "--add-music", "musique"),
    ):
        parser.add_argument(
            flag,
            metavar="DOSSIER",
            type=Path,
            action="append",
            default=[],
            dest=f"add_{content_type.value}",
            help=f"ajoute ce dossier comme source de {label} (option répétable)",
        )
    parser.add_argument(
        "--demo",
        metavar="DOSSIER",
        type=Path,
        help="médiathèque de démonstration : ajoute ses dossiers Films, Series et Musique, "
        "puis lance le scan (voir scripts/demo_library.py)",
    )
    parser.add_argument(
        "--scan",
        action="store_true",
        help="scanne toutes les sources au démarrage, puis recharge la médiathèque",
    )
    args, _qt_args = parser.parse_known_args(argv)
    return args


# Sous-dossiers de la médiathèque de démonstration (scripts/demo_library.py).
DEMO_FOLDERS = {
    "Films": ContentType.MOVIES,
    "Series": ContentType.SHOWS,
    "Musique": ContentType.MUSIC,
}


def sources_to_add(args: argparse.Namespace) -> list[tuple[Path, ContentType]]:
    """Dossiers demandés en ligne de commande, avec leur type de contenu."""
    sources = [
        (folder, content_type)
        for content_type in ContentType
        for folder in getattr(args, f"add_{content_type.value}")
    ]
    if args.demo is not None:
        sources += [
            (args.demo / name, content_type)
            for name, content_type in DEMO_FOLDERS.items()
            if (args.demo / name).is_dir()
        ]
    return sources


async def prepare_library(
    library: LibraryService,
    sources: list[tuple[Path, ContentType]],
    scan: bool,
    on_ready: Callable[[], None],
) -> None:
    """Ajoute les sources demandées et lance le scan, hors du thread principal.

    Une source déjà connue est ignorée ; une source inaccessible est journalisée sans
    empêcher le scan des autres. ``on_ready`` est appelée à la fin, pour recharger
    l'interface.
    """
    for folder, content_type in sources:
        try:
            await library.add_source(folder, content_type)
        except SourceAlreadyExistsError:
            log.info("Source déjà présente : %s", folder)
        except LibraryError as error:
            log.error("%s", error)
    if scan or sources:
        summary = await library.scan_all()
        for failure in summary.errors:
            log.error("%s", failure)
        log.info(
            "Scan terminé : %d médias ajoutés, %d reconnus",
            sum(len(report.added) for report in summary.reports),
            sum(report.identified for report in summary.reports),
        )
    on_ready()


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

    session_factory = create_session_factory(engine)
    player = create_player()
    window = MainWindow(
        player, MovieService(session_factory), progress=ProgressService(session_factory)
    )
    window.show()
    if args.play is not None:
        window.play(args.play.resolve().as_uri(), args.play.stem)

    with loop:
        sources = sources_to_add(args)
        if sources or args.scan:
            library = LibraryService(session_factory)
            loop.create_task(prepare_library(library, sources, args.scan, window.library.refresh))
        loop.run_until_complete(quit_event.wait())

    # Ordre imposé par libmpv : la scène (et son contexte de rendu) avant le lecteur.
    window.dispose()
    if player is not None:
        player.shutdown()
    engine.dispose()
