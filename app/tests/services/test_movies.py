import asyncio
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from mediacenter.library import create_session_factory, open_database
from mediacenter.library.models import (
    ContentType,
    Media,
    MediaKind,
    MediaStatus,
    Movie,
    Source,
    SourceKind,
)
from mediacenter.library.progress import save_position
from mediacenter.services.movies import MovieService, list_movies, media_uri


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    engine = open_database(tmp_path / "library.db")
    yield engine
    engine.dispose()


def add_movie(
    session: Session,
    source: Source,
    path: str,
    title: str,
    year: int | None = None,
    status: MediaStatus = MediaStatus.PRESENT,
) -> None:
    media = Media(source=source, path=path, kind=MediaKind.VIDEO, size=1, mtime_ns=1, status=status)
    session.add(Movie(media=media, title=title, year=year))


@pytest.fixture
def populated(engine: Engine) -> Engine:
    with create_session_factory(engine)() as session:
        local = Source(
            name="Films", kind=SourceKind.LOCAL, content_type=ContentType.MOVIES, uri="/srv/films"
        )
        nas = Source(
            name="NAS",
            kind=SourceKind.SMB,
            content_type=ContentType.MOVIES,
            uri="smb://nas/videos/",
        )
        off = Source(
            name="Ancien disque",
            kind=SourceKind.LOCAL,
            content_type=ContentType.MOVIES,
            uri="/mnt/old",
            enabled=False,
        )
        add_movie(session, local, "Sintel (2010).mkv", "Sintel", 2010)
        add_movie(session, local, "big_buck_bunny.mp4", "Big Buck Bunny", 2008)
        add_movie(session, nas, "Tears of Steel/tos 1080p.mkv", "Tears of Steel", 2012)
        add_movie(session, local, "gone.mkv", "Absent", status=MediaStatus.MISSING)
        add_movie(session, off, "elephants.mkv", "Elephants Dream", 2006)
        session.commit()
    return engine


def test_media_uri() -> None:
    assert media_uri(SourceKind.LOCAL, "/srv/films", "Sintel (2010).mkv") == (
        "file:///srv/films/Sintel%20%282010%29.mkv"
    )
    assert media_uri(SourceKind.SMB, "smb://nas/videos/", "a b/c.mkv") == (
        "smb://nas/videos/a%20b/c.mkv"
    )


def test_list_movies_sorted_present_and_enabled_only(populated: Engine) -> None:
    with create_session_factory(populated)() as session:
        movies = list_movies(session)

    assert [m.title for m in movies] == ["Big Buck Bunny", "Sintel", "Tears of Steel"]
    assert movies[0].year == 2008
    assert movies[2].uri == "smb://nas/videos/Tears%20of%20Steel/tos%201080p.mkv"


def test_list_movies_empty(engine: Engine) -> None:
    with create_session_factory(engine)() as session:
        assert list_movies(session) == []


def test_service_runs_query(populated: Engine) -> None:
    service = MovieService(create_session_factory(populated))
    movies = asyncio.run(service.list_movies())
    assert len(movies) == 3


def test_list_movies_gives_resume_position_and_watched(populated: Engine) -> None:
    factory = create_session_factory(populated)
    with factory() as session:
        movies = {m.title: m for m in list_movies(session)}
        save_position(session, movies["Sintel"].media_id, 312.0, 888.0)
        save_position(session, movies["Big Buck Bunny"].media_id, 590.0, 600.0)
        session.commit()

    with factory() as session:
        movies = {m.title: m for m in list_movies(session)}

    assert (movies["Sintel"].resume_s, movies["Sintel"].watched) == (312.0, False)
    assert (movies["Big Buck Bunny"].resume_s, movies["Big Buck Bunny"].watched) == (None, True)
    assert movies["Tears of Steel"].resume_s is None
