"""Scan des sources : trouve les fichiers de médias et les enregistre en base.

Le scan parcourt le dossier d'une source et enregistre chaque fichier de média trouvé
avec son chemin, sa taille et sa date de modification. Un fichier déjà connu n'est pas
modifié.

Si le dossier de la source est inaccessible, rien n'est modifié : la médiathèque reste
consultable.

Le rapport donne les identifiants des médias ajoutés : la reconnaissance et
l'enrichissement ne traitent que ceux-là.

Ces fonctions touchent le disque et la base : elles ne doivent pas être appelées depuis
le thread principal (voir ``LibraryService``).
"""

import logging
import os
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from mediacenter.library.errors import (
    SourceNotFoundError,
    SourceUnavailableError,
    UnsupportedSourceKindError,
)
from mediacenter.library.identify import identify_media
from mediacenter.library.models import (
    ContentType,
    Media,
    MediaKind,
    MediaStatus,
    Source,
    SourceKind,
    utcnow,
)

log = logging.getLogger(__name__)

VIDEO_EXTENSIONS = frozenset({".mkv", ".mp4", ".m4v", ".webm", ".avi", ".mov", ".ts"})
AUDIO_EXTENSIONS = frozenset({".mp3", ".flac", ".ogg", ".oga", ".opus", ".m4a", ".wav"})

# Type de fichier attendu selon le type de contenu de la source.
MEDIA_KIND_BY_CONTENT = {
    ContentType.MOVIES: MediaKind.VIDEO,
    ContentType.SHOWS: MediaKind.VIDEO,
    ContentType.MUSIC: MediaKind.AUDIO,
}
EXTENSIONS_BY_KIND = {
    MediaKind.VIDEO: VIDEO_EXTENSIONS,
    MediaKind.AUDIO: AUDIO_EXTENSIONS,
}

# Fréquence des notifications de progression pendant le parcours du disque.
PROGRESS_EVERY = 50

# Appelée avec le nombre de fichiers de médias trouvés jusque-là.
ProgressCallback = Callable[[int], None]


# --- Événements publiés sur le bus (voir mediacenter.events) -----------------------------


@dataclass(frozen=True)
class ScanStarted:
    source_id: int


@dataclass(frozen=True)
class ScanProgress:
    source_id: int
    files_found: int


@dataclass(frozen=True)
class ScanFinished:
    report: "ScanReport"


@dataclass(frozen=True)
class ScanFailed:
    source_id: int
    message: str


# --- Résultats ----------------------------------------------------------------------------


@dataclass(frozen=True)
class FoundFile:
    """Fichier de média trouvé sur le disque."""

    # Chemin relatif à la racine de la source, séparateur « / ».
    path: str
    size: int
    mtime_ns: int


@dataclass(frozen=True)
class WalkResult:
    """Résultat du parcours d'un dossier."""

    files: list[FoundFile]
    # Sous-dossiers illisibles (chemins relatifs).
    unreadable_dirs: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ScanReport:
    """Bilan du scan d'une source."""

    source_id: int
    # Identifiants des médias ajoutés.
    added: list[int]
    # Fichiers déjà connus, laissés tels quels.
    unchanged: int
    unreadable_dirs: list[str]
    duration_s: float = 0.0
    # Médias ajoutés dont le film ou l'épisode a été reconnu d'après le nom du fichier.
    identified: int = 0

    @property
    def to_process(self) -> list[int]:
        """Médias à passer à la reconnaissance et à l'enrichissement."""
        return self.added


# --- Parcours du disque -------------------------------------------------------------------


def walk_media_files(
    root: Path, extensions: Iterable[str], on_progress: ProgressCallback | None = None
) -> WalkResult:
    """Parcourt ``root`` récursivement et renvoie les fichiers dont l'extension est attendue.

    Les fichiers et dossiers cachés (nom commençant par « . ») sont ignorés. Les liens
    symboliques vers des dossiers ne sont pas suivis, pour éviter les boucles. Un
    sous-dossier illisible est noté dans ``unreadable_dirs`` et le parcours continue ; si
    c'est ``root`` lui-même, l'``OSError`` est propagée.
    """
    wanted = frozenset(ext.lower() for ext in extensions)
    files: list[FoundFile] = []
    unreadable: list[str] = []
    pending = [root]

    while pending:
        folder = pending.pop()
        try:
            entries = list(os.scandir(folder))
        except OSError as error:
            if folder == root:
                raise
            log.warning("Dossier illisible ignoré pendant le scan : %s (%s)", folder, error)
            unreadable.append(folder.relative_to(root).as_posix())
            continue

        for entry in entries:
            if entry.name.startswith("."):
                continue
            try:
                if entry.is_dir(follow_symlinks=False):
                    pending.append(Path(entry.path))
                elif entry.is_file() and Path(entry.name).suffix.lower() in wanted:
                    stat = entry.stat()
                    relative = Path(entry.path).relative_to(root).as_posix()
                    files.append(FoundFile(relative, stat.st_size, stat.st_mtime_ns))
                    if on_progress is not None and len(files) % PROGRESS_EVERY == 0:
                        on_progress(len(files))
            except OSError as error:
                # Fichier supprimé entre la liste et le stat, lien cassé, droits…
                log.warning("Fichier ignoré pendant le scan : %s (%s)", entry.path, error)

    if on_progress is not None:
        on_progress(len(files))
    files.sort(key=lambda found: found.path)
    return WalkResult(files, sorted(unreadable))


# --- Mise à jour de la base ---------------------------------------------------------------


def apply_scan(session: Session, source: Source, walk: WalkResult) -> ScanReport:
    """Enregistre les fichiers du parcours que ``source`` ne connaît pas encore.

    Ne fait pas de ``commit`` : l'appelant valide la transaction.
    """
    kind = MEDIA_KIND_BY_CONTENT[source.content_type]
    known = set(session.scalars(select(Media.path).where(Media.source_id == source.id)))

    added = [
        Media(
            source_id=source.id,
            path=found.path,
            kind=kind,
            size=found.size,
            mtime_ns=found.mtime_ns,
            status=MediaStatus.PRESENT,
        )
        for found in walk.files
        if found.path not in known
    ]
    session.add_all(added)
    source.last_scan_at = utcnow()
    session.flush()

    return ScanReport(
        source_id=source.id,
        added=[media.id for media in added],
        unchanged=len(walk.files) - len(added),
        unreadable_dirs=walk.unreadable_dirs,
    )


def scan_source(
    session: Session, source_id: int, on_progress: ProgressCallback | None = None
) -> ScanReport:
    """Scanne une source et enregistre les fichiers de médias qu'elle contient.

    Si le dossier de la source est introuvable ou illisible, lève
    ``SourceUnavailableError`` sans rien modifier : les médias connus sont conservés.
    """
    started = time.perf_counter()
    source = session.get(Source, source_id)
    if source is None:
        raise SourceNotFoundError(source_id)
    if source.kind is not SourceKind.LOCAL:
        raise UnsupportedSourceKindError(source.kind.value)

    root = Path(source.uri)
    extensions = EXTENSIONS_BY_KIND[MEDIA_KIND_BY_CONTENT[source.content_type]]
    try:
        if not root.is_dir():
            raise SourceUnavailableError(source.name, source.uri)
        walk = walk_media_files(root, extensions, on_progress)
    except OSError as error:
        raise SourceUnavailableError(source.name, source.uri) from error

    report = apply_scan(session, source, walk)
    identified = identify_media(session, report.added)
    report = replace(report, identified=identified, duration_s=time.perf_counter() - started)
    log.info(
        "Scan de « %s » en %.2f s : %d ajoutés (%d reconnus), %d déjà connus",
        source.name,
        report.duration_s,
        len(report.added),
        report.identified,
        report.unchanged,
    )
    return report
