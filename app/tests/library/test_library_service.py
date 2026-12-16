import asyncio
from pathlib import Path

import pytest
from sqlalchemy import Engine

from mediacenter.events import EventBus
from mediacenter.library import create_session_factory
from mediacenter.library.errors import (
    SourceNotFoundError,
    SourcePathNotFoundError,
    SourceUnavailableError,
)
from mediacenter.library.models import ContentType
from mediacenter.library.scanner import (
    PROGRESS_EVERY,
    ScanFailed,
    ScanFinished,
    ScanProgress,
    ScanStarted,
)
from mediacenter.services import LibraryService, ScanSummary


@pytest.fixture
def service(engine: Engine) -> LibraryService:
    return LibraryService(create_session_factory(engine))


def test_add_list_remove(service: LibraryService, tmp_path: Path) -> None:
    folder = tmp_path / "Musique"
    folder.mkdir()

    source = asyncio.run(service.add_source(folder, ContentType.MUSIC))
    # Les attributs restent lisibles une fois la session fermée.
    assert source.name == "Musique"
    assert source.content_type is ContentType.MUSIC

    # Une nouvelle session voit la source : l'ajout a bien été validé en base.
    listed = asyncio.run(service.list_sources())
    assert [s.id for s in listed] == [source.id]
    assert asyncio.run(service.list_sources(ContentType.MOVIES)) == []

    asyncio.run(service.remove_source(source.id))
    assert asyncio.run(service.list_sources()) == []


def test_missing_path_raises_and_saves_nothing(service: LibraryService, tmp_path: Path) -> None:
    with pytest.raises(SourcePathNotFoundError):
        asyncio.run(service.add_source(tmp_path / "nope", ContentType.MOVIES))
    assert asyncio.run(service.list_sources()) == []


def test_remove_unknown_id_raises(service: LibraryService) -> None:
    with pytest.raises(SourceNotFoundError):
        asyncio.run(service.remove_source(999))


def make_movies_folder(tmp_path: Path, name: str, count: int) -> Path:
    folder = tmp_path / name
    folder.mkdir()
    for i in range(count):
        (folder / f"film{i}.mkv").write_bytes(b"x" * (i + 1))
    return folder


def test_scan_publishes_progress_on_the_bus(engine: Engine, tmp_path: Path) -> None:
    bus = EventBus()
    events: list[object] = []
    for event_type in (ScanStarted, ScanProgress, ScanFinished, ScanFailed):
        bus.subscribe(event_type, events.append)
    service = LibraryService(create_session_factory(engine), bus)
    folder = make_movies_folder(tmp_path, "Films", PROGRESS_EVERY + 1)

    async def scenario() -> None:
        source = await service.add_source(folder, ContentType.MOVIES)
        report = await service.scan_source(source.id)
        assert len(report.added) == PROGRESS_EVERY + 1

    asyncio.run(scenario())

    assert [type(e) for e in events] == [ScanStarted, ScanProgress, ScanProgress, ScanFinished]
    started = events[0]
    assert isinstance(started, ScanStarted)
    assert events[1:3] == [
        ScanProgress(started.source_id, PROGRESS_EVERY),
        ScanProgress(started.source_id, PROGRESS_EVERY + 1),
    ]


def test_scan_result_is_saved(service: LibraryService, tmp_path: Path) -> None:
    folder = make_movies_folder(tmp_path, "Films", 2)

    async def scenario() -> None:
        source = await service.add_source(folder, ContentType.MOVIES)
        await service.scan_source(source.id)
        # Deuxième scan, nouvelle session : les médias du premier ont bien été validés.
        report = await service.scan_source(source.id)
        assert report.unchanged == 2

    asyncio.run(scenario())


def test_scan_all_continues_after_an_unavailable_source(engine: Engine, tmp_path: Path) -> None:
    bus = EventBus()
    failures: list[ScanFailed] = []
    bus.subscribe(ScanFailed, failures.append)
    service = LibraryService(create_session_factory(engine), bus)
    ok = make_movies_folder(tmp_path, "ok", 1)
    broken = make_movies_folder(tmp_path, "broken", 0)

    async def scenario() -> ScanSummary:
        await service.add_source(broken, ContentType.MOVIES)
        await service.add_source(ok, ContentType.MOVIES)
        broken.rmdir()
        return await service.scan_all()

    summary = asyncio.run(scenario())

    assert [len(r.added) for r in summary.reports] == [1]
    assert len(summary.errors) == 1
    assert isinstance(summary.errors[0], SourceUnavailableError)
    assert len(failures) == 1 and "broken" in failures[0].message
