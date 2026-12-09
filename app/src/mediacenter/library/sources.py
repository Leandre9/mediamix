"""Gestion des sources locales : ajout, liste, suppression.

Ces fonctions reçoivent une session et ne font pas de ``commit`` : c'est l'appelant
(le service) qui décide de valider la transaction. Elles touchent le disque et la base,
donc elles ne doivent pas être appelées depuis le thread principal.
"""

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from mediacenter.library.errors import (
    SourceAlreadyExistsError,
    SourceNotFoundError,
    SourcePathNotADirectoryError,
    SourcePathNotFoundError,
)
from mediacenter.library.models import ContentType, Source, SourceKind


def add_local_source(
    session: Session,
    path: Path | str,
    content_type: ContentType,
    name: str | None = None,
) -> Source:
    """Ajoute un dossier local comme source. Le nom par défaut est celui du dossier."""
    folder = Path(path).expanduser()
    if not folder.exists():
        raise SourcePathNotFoundError(folder)
    if not folder.is_dir():
        raise SourcePathNotADirectoryError(folder)

    folder = folder.resolve()
    uri = str(folder)
    if session.scalar(select(Source.id).where(Source.uri == uri)) is not None:
        raise SourceAlreadyExistsError(folder)

    source = Source(
        name=name or folder.name or uri,
        kind=SourceKind.LOCAL,
        content_type=content_type,
        uri=uri,
    )
    session.add(source)
    session.flush()
    return source


def list_sources(session: Session, content_type: ContentType | None = None) -> list[Source]:
    """Liste les sources, éventuellement filtrées par type de contenu, triées par nom."""
    query = select(Source).order_by(Source.name, Source.id)
    if content_type is not None:
        query = query.where(Source.content_type == content_type)
    return list(session.scalars(query))


def remove_source(session: Session, source_id: int) -> None:
    """Supprime une source et, en cascade, les médias qu'elle contient."""
    source = session.get(Source, source_id)
    if source is None:
        raise SourceNotFoundError(source_id)
    session.delete(source)
    session.flush()
