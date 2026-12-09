import asyncio
from pathlib import Path

import pytest
from sqlalchemy import Engine

from mediacenter.library import create_session_factory
from mediacenter.library.errors import SourceNotFoundError, SourcePathNotFoundError
from mediacenter.library.models import ContentType
from mediacenter.services import LibraryService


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
