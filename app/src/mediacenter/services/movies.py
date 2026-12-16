"""Service des films : lecture de la médiathèque pour l'interface et l'API."""

import asyncio
from dataclasses import dataclass
from pathlib import PurePosixPath
from urllib.parse import quote

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from mediacenter.library.models import (
    Media,
    MediaStatus,
    Movie,
    PlaybackPosition,
    Source,
    SourceKind,
)


@dataclass(frozen=True)
class MovieSummary:
    """Ce qu'il faut pour afficher un film dans une liste et le lancer."""

    media_id: int
    title: str
    year: int | None
    poster_path: str | None
    uri: str
    # Position de reprise en secondes, si le film a été entamé.
    resume_s: float | None = None
    watched: bool = False


def media_uri(kind: SourceKind, source_uri: str, path: str) -> str:
    """Adresse lisible par le lecteur d'un fichier, à partir de sa source et de son chemin
    relatif (séparateur ``/``)."""
    if kind is SourceKind.LOCAL:
        return (PurePosixPath(source_uri) / path).as_uri()
    return f"{source_uri.rstrip('/')}/{quote(path)}"


def list_movies(session: Session) -> list[MovieSummary]:
    """Films présents sur une source active, triés par titre puis par année."""
    rows = session.execute(
        select(
            Movie, Media.path, Media.watched, Source.kind, Source.uri, PlaybackPosition.position_s
        )
        .join(Media, Movie.media_id == Media.id)
        .join(Source, Media.source_id == Source.id)
        .outerjoin(PlaybackPosition, PlaybackPosition.media_id == Media.id)
        .where(Media.status == MediaStatus.PRESENT, Source.enabled.is_(True))
        .order_by(func.lower(Movie.title), Movie.year)
    ).all()
    return [
        MovieSummary(
            media_id=movie.media_id,
            title=movie.title,
            year=movie.year,
            poster_path=movie.poster_path,
            uri=media_uri(kind, source_uri, path),
            resume_s=resume_s,
            watched=watched,
        )
        for movie, path, watched, kind, source_uri, resume_s in rows
    ]


class MovieService:
    """Accès aux films ; les requêtes tournent hors du thread principal."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def _list_movies(self) -> list[MovieSummary]:
        with self._session_factory() as session:
            return list_movies(session)

    async def list_movies(self) -> list[MovieSummary]:
        return await asyncio.to_thread(self._list_movies)
