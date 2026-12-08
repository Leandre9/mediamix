from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from mediacenter.library.errors import (
    LibraryError,
    SourceAlreadyExistsError,
    SourceNotFoundError,
    SourcePathNotADirectoryError,
    SourcePathNotFoundError,
)
from mediacenter.library.models import ContentType, Media, MediaKind, SourceKind
from mediacenter.library.sources import add_local_source, list_sources, remove_source


def make_dir(tmp_path: Path, name: str) -> Path:
    folder = tmp_path / name
    folder.mkdir()
    return folder


def test_add_then_list(session: Session, tmp_path: Path) -> None:
    folder = make_dir(tmp_path, "Films")
    source = add_local_source(session, folder, ContentType.MOVIES)

    assert source.id is not None
    assert source.name == "Films"
    assert source.kind is SourceKind.LOCAL
    assert source.content_type is ContentType.MOVIES
    assert source.uri == str(folder.resolve())
    assert list_sources(session) == [source]


def test_custom_name(session: Session, tmp_path: Path) -> None:
    source = add_local_source(session, make_dir(tmp_path, "mp3"), ContentType.MUSIC, "Ma musique")
    assert source.name == "Ma musique"


def test_list_filters_by_content_type(session: Session, tmp_path: Path) -> None:
    movies = add_local_source(session, make_dir(tmp_path, "Films"), ContentType.MOVIES)
    shows = add_local_source(session, make_dir(tmp_path, "Series"), ContentType.SHOWS)

    assert list_sources(session, ContentType.MOVIES) == [movies]
    assert list_sources(session, ContentType.SHOWS) == [shows]
    assert list_sources(session, ContentType.MUSIC) == []


def test_list_is_sorted_by_name(session: Session, tmp_path: Path) -> None:
    b = add_local_source(session, make_dir(tmp_path, "b"), ContentType.MOVIES)
    a = add_local_source(session, make_dir(tmp_path, "a"), ContentType.MOVIES)
    assert list_sources(session) == [a, b]


def test_missing_path_raises_explicit_error(session: Session, tmp_path: Path) -> None:
    missing = tmp_path / "nope"
    with pytest.raises(SourcePathNotFoundError, match="n'existe pas") as error:
        add_local_source(session, missing, ContentType.MOVIES)
    assert error.value.path == missing
    assert str(missing) in str(error.value)
    assert list_sources(session) == []


def test_file_instead_of_folder_is_rejected(session: Session, tmp_path: Path) -> None:
    file = tmp_path / "film.mkv"
    file.touch()
    with pytest.raises(SourcePathNotADirectoryError):
        add_local_source(session, file, ContentType.MOVIES)


def test_same_folder_twice_is_rejected(session: Session, tmp_path: Path) -> None:
    folder = make_dir(tmp_path, "Films")
    add_local_source(session, folder, ContentType.MOVIES)
    # Même dossier écrit autrement : il doit être reconnu comme doublon.
    with pytest.raises(SourceAlreadyExistsError):
        add_local_source(session, folder / ".." / "Films", ContentType.SHOWS)


def test_remove(session: Session, tmp_path: Path) -> None:
    keep = add_local_source(session, make_dir(tmp_path, "a"), ContentType.MOVIES)
    gone = add_local_source(session, make_dir(tmp_path, "b"), ContentType.MOVIES)

    remove_source(session, gone.id)

    assert list_sources(session) == [keep]


def test_remove_also_removes_media(session: Session, tmp_path: Path) -> None:
    source = add_local_source(session, make_dir(tmp_path, "Films"), ContentType.MOVIES)
    session.add(Media(source=source, path="a.mkv", kind=MediaKind.VIDEO, size=1, mtime_ns=1))
    session.flush()

    remove_source(session, source.id)

    assert session.scalars(select(Media)).all() == []


def test_remove_unknown_id_raises(session: Session) -> None:
    with pytest.raises(SourceNotFoundError):
        remove_source(session, 999)


def test_all_errors_are_library_errors() -> None:
    for error in (
        SourcePathNotFoundError,
        SourcePathNotADirectoryError,
        SourceAlreadyExistsError,
        SourceNotFoundError,
    ):
        assert issubclass(error, LibraryError)
