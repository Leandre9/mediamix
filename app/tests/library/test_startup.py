"""Options de démarrage qui préparent la médiathèque (--add-movies, --scan…)."""

import asyncio
from pathlib import Path

from sqlalchemy import Engine

from mediacenter.app import parse_args, prepare_library, sources_to_add
from mediacenter.library import create_session_factory
from mediacenter.library.models import ContentType
from mediacenter.services import LibraryService
from mediacenter.services.movies import MovieService


def test_parse_source_options() -> None:
    args = parse_args(
        ["--add-movies", "Films", "--add-shows", "Séries", "--add-movies", "Autres", "--scan"]
    )

    assert sources_to_add(args) == [
        (Path("Films"), ContentType.MOVIES),
        (Path("Autres"), ContentType.MOVIES),
        (Path("Séries"), ContentType.SHOWS),
    ]
    assert args.scan is True


def test_demo_option_adds_the_demo_folders(tmp_path: Path) -> None:
    for name in ("Films", "Series"):
        (tmp_path / name).mkdir()

    args = parse_args(["--demo", str(tmp_path)])

    assert sources_to_add(args) == [
        (tmp_path / "Films", ContentType.MOVIES),
        (tmp_path / "Series", ContentType.SHOWS),
    ]


def test_prepare_library_adds_scans_and_reloads(engine: Engine, tmp_path: Path) -> None:
    films = tmp_path / "Films"
    films.mkdir()
    (films / "Sintel.2010.720p.mkv").write_bytes(b"data")
    factory = create_session_factory(engine)
    library = LibraryService(factory)
    reloads: list[bool] = []

    async def scenario() -> None:
        sources = [(films, ContentType.MOVIES), (tmp_path / "absent", ContentType.MOVIES)]
        await prepare_library(library, sources, True, lambda: reloads.append(True))
        # Deuxième démarrage avec les mêmes options : la source existe déjà.
        await prepare_library(library, sources[:1], True, lambda: reloads.append(True))

    asyncio.run(scenario())

    movies = asyncio.run(MovieService(factory).list_movies())
    assert [(m.title, m.year) for m in movies] == [("Sintel", 2010)]
    assert reloads == [True, True]
