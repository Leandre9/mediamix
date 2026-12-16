import asyncio
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine

from mediacenter.library import create_session_factory, open_database
from mediacenter.library.errors import MediaNotFoundError
from mediacenter.library.models import ContentType, Media, MediaKind, Source, SourceKind
from mediacenter.library.progress import resume_position
from mediacenter.services import ProgressService


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    engine = open_database(tmp_path / "library.db")
    yield engine
    engine.dispose()


def create_media(engine: Engine) -> int:
    """Insère une source locale et un média de test, puis renvoie l'identifiant du média."""
    with create_session_factory(engine).begin() as session:
        source = Source(
            name="Films",
            kind=SourceKind.LOCAL,
            content_type=ContentType.MOVIES,
            uri="/srv/films",
        )
        media = Media(source=source, path="sintel.mkv", kind=MediaKind.VIDEO, size=1, mtime_ns=1)
        session.add(media)
    return media.id


def test_save_then_resume_commits_transaction(engine: Engine) -> None:
    media_id = create_media(engine)
    service = ProgressService(create_session_factory(engine))

    async def scenario() -> tuple[float | None, bool, float | None]:
        before = await service.resume_position(media_id)
        watched = await service.save_position(media_id, 145.5, 888.0)
        after = await service.resume_position(media_id)
        return before, watched, after

    before, watched, after = asyncio.run(scenario())
    assert before is None
    assert watched is False
    assert after == 145.5

    # Vérifie dans une nouvelle session que la transaction a bien été validée en base.
    with create_session_factory(engine)() as check_session:
        assert resume_position(check_session, media_id) == 145.5


def test_save_marks_watched_and_commits(engine: Engine) -> None:
    media_id = create_media(engine)
    service = ProgressService(create_session_factory(engine))

    async def scenario() -> tuple[bool, bool, float | None]:
        first = await service.save_position(media_id, 40.0, 100.0)
        second = await service.save_position(media_id, 95.0, 100.0)
        resumed = await service.resume_position(media_id)
        return first, second, resumed

    first, second, resumed = asyncio.run(scenario())
    assert first is False
    assert second is True
    assert resumed is None

    with create_session_factory(engine)() as check_session:
        reloaded = check_session.get(Media, media_id)
        assert reloaded is not None
        assert reloaded.watched is True
        assert resume_position(check_session, media_id) is None


def test_save_unknown_media_raises(engine: Engine) -> None:
    service = ProgressService(create_session_factory(engine))
    with pytest.raises(MediaNotFoundError):
        asyncio.run(service.save_position(999, 30.0, 100.0))
