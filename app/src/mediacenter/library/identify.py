"""Enregistrement de la reconnaissance : crée les films et les épisodes des médias scannés.

Le type de contenu de la source décide de ce qui est créé : un film pour une source de
films, un épisode (avec sa série et sa saison) pour une source de séries. Les médias
audio et ceux déjà reconnus sont laissés de côté.

Comme le scan, ces fonctions touchent la base : elles ne doivent pas être appelées depuis
le thread principal, et elles ne font pas de ``commit``.
"""

import logging
from collections.abc import Iterable
from pathlib import PurePosixPath

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mediacenter.library.models import (
    ContentType,
    Episode,
    Media,
    MediaKind,
    Movie,
    Season,
    Series,
    Source,
)
from mediacenter.library.recognition import EpisodeGuess, MovieGuess, guess_video

log = logging.getLogger(__name__)


def identify_media(session: Session, media_ids: Iterable[int]) -> int:
    """Reconnaît les médias vidéo donnés et crée leur film ou leur épisode.

    Renvoie le nombre de médias reconnus.
    """
    ids = list(media_ids)
    if not ids:
        return 0
    rows = session.execute(
        select(Media, Source)
        .join(Source, Media.source_id == Source.id)
        .where(Media.id.in_(ids), Media.kind == MediaKind.VIDEO)
    ).all()

    identified = 0
    for media, source in rows:
        if media.movie is not None or media.episode is not None:
            continue
        guess = guess_video(media.path)
        if source.content_type is ContentType.SHOWS:
            _add_episode(session, media, source, guess)
        else:
            _add_movie(session, media, guess)
        identified += 1
    session.flush()
    return identified


def _add_movie(session: Session, media: Media, guess: MovieGuess | EpisodeGuess) -> None:
    """Film d'une source de films. Un nom d'épisode y garde le nom de la série comme titre."""
    if isinstance(guess, MovieGuess):
        title, year = guess.title, guess.year
    else:
        title = guess.show or PurePosixPath(media.path).stem
        year = None
    session.add(Movie(media=media, title=title, year=year))


def _add_episode(
    session: Session, media: Media, source: Source, guess: MovieGuess | EpisodeGuess
) -> None:
    """Épisode d'une source de séries, rattaché à sa série et à sa saison."""
    if isinstance(guess, EpisodeGuess):
        show, season_number, number, title = guess.show, guess.season, guess.episode, guess.title
    else:
        # Pas de numéro d'épisode : rangé en saison 0 (« hors saison ») sous son propre titre.
        show, season_number, number, title = guess.title, 0, 0, guess.title
        log.info("Épisode sans numéro, rangé hors saison : %s", media.path)
    series = _series(session, show or source.name)
    season = _season(session, series, season_number)
    session.add(Episode(season=season, media=media, number=number, title=title))


def _series(session: Session, title: str) -> Series:
    """Série de ce titre (casse ignorée), créée au besoin."""
    # L'autoflush rend visibles les séries créées plus tôt dans la même transaction.
    existing = session.scalars(
        select(Series).where(func.lower(Series.title) == title.lower())
    ).first()
    if existing is not None:
        return existing
    series = Series(title=title)
    session.add(series)
    return series


def _season(session: Session, series: Series, number: int) -> Season:
    """Saison ``number`` de la série, créée au besoin."""
    for season in series.seasons:
        if season.number == number:
            return season
    season = Season(series=series, number=number)
    session.add(season)
    return season
