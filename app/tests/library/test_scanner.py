import os
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from mediacenter.library.errors import (
    SourceNotFoundError,
    SourceUnavailableError,
    UnsupportedSourceKindError,
)
from mediacenter.library.models import (
    ContentType,
    Media,
    MediaKind,
    MediaStatus,
    Source,
    SourceKind,
)
from mediacenter.library.scanner import (
    PROGRESS_EVERY,
    VIDEO_EXTENSIONS,
    scan_source,
    walk_media_files,
)
from mediacenter.library.sources import add_local_source

# Date de modification fixe : les tests ne dépendent pas de l'horloge.
MTIME_NS = 1_700_000_000_000_000_000


def write(root: Path, relative: str, content: bytes = b"data", mtime_ns: int = MTIME_NS) -> Path:
    file = root / relative
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(content)
    os.utime(file, ns=(mtime_ns, mtime_ns))
    return file


def all_media(session: Session) -> dict[str, Media]:
    return {media.path: media for media in session.scalars(select(Media))}


@pytest.fixture
def films(tmp_path: Path) -> Path:
    folder = tmp_path / "Films"
    folder.mkdir()
    return folder


@pytest.fixture
def source(session: Session, films: Path) -> Source:
    return add_local_source(session, films, ContentType.MOVIES)


# --- Parcours du disque -------------------------------------------------------------------


def test_walk_is_recursive_and_filters_extensions(films: Path) -> None:
    write(films, "Big Buck Bunny (2008).mkv")
    write(films, "Sintel/Sintel.2010.MP4")
    write(films, "Sintel/poster.jpg")
    write(films, "notes.txt")

    result = walk_media_files(films, VIDEO_EXTENSIONS)

    assert [f.path for f in result.files] == [
        "Big Buck Bunny (2008).mkv",
        "Sintel/Sintel.2010.MP4",
    ]
    assert result.unreadable_dirs == []


def test_walk_records_size_and_mtime(films: Path) -> None:
    write(films, "a.webm", b"12345", mtime_ns=MTIME_NS + 7)

    (found,) = walk_media_files(films, VIDEO_EXTENSIONS).files

    assert (found.size, found.mtime_ns) == (5, MTIME_NS + 7)


def test_walk_ignores_hidden_files_and_folders(films: Path) -> None:
    write(films, ".hidden.mkv")
    write(films, ".trash/film.mkv")
    write(films, "visible.mkv")

    assert [f.path for f in walk_media_files(films, VIDEO_EXTENSIONS).files] == ["visible.mkv"]


def test_walk_does_not_follow_symlinked_folders(films: Path) -> None:
    write(films, "sub/film.mkv")
    # Lien vers le dossier parent : le suivre ferait boucler le parcours.
    (films / "sub" / "loop").symlink_to(films, target_is_directory=True)

    assert [f.path for f in walk_media_files(films, VIDEO_EXTENSIONS).files] == ["sub/film.mkv"]


@pytest.mark.skipif(os.geteuid() == 0, reason="root lit tous les dossiers")
def test_walk_skips_unreadable_subfolder(films: Path) -> None:
    write(films, "locked/a.mkv")
    write(films, "b.mkv")
    locked = films / "locked"
    locked.chmod(0)
    try:
        result = walk_media_files(films, VIDEO_EXTENSIONS)
    finally:
        locked.chmod(0o755)

    assert [f.path for f in result.files] == ["b.mkv"]
    assert result.unreadable_dirs == ["locked"]


def test_walk_reports_progress(films: Path) -> None:
    for i in range(PROGRESS_EVERY + 1):
        write(films, f"film{i}.mkv")
    progress: list[int] = []

    walk_media_files(films, VIDEO_EXTENSIONS, progress.append)

    assert progress == [PROGRESS_EVERY, PROGRESS_EVERY + 1]


# --- Scan initial -------------------------------------------------------------------------


def test_initial_scan_records_every_media_file(
    session: Session, source: Source, films: Path
) -> None:
    write(films, "Big Buck Bunny (2008).mkv", b"x" * 10)
    write(films, "Sintel/Sintel.2010.mp4", b"x" * 20, mtime_ns=MTIME_NS + 1)
    write(films, "song.mp3")  # Une source de films ignore l'audio.

    report = scan_source(session, source.id)

    media = all_media(session)
    assert set(media) == {"Big Buck Bunny (2008).mkv", "Sintel/Sintel.2010.mp4"}
    sintel = media["Sintel/Sintel.2010.mp4"]
    assert (sintel.size, sintel.mtime_ns) == (20, MTIME_NS + 1)
    assert sintel.kind is MediaKind.VIDEO
    assert sintel.status is MediaStatus.PRESENT
    assert sorted(report.added) == sorted(m.id for m in media.values())
    assert report.to_process == report.added
    assert source.last_scan_at is not None


def test_music_source_records_audio_files(session: Session, tmp_path: Path) -> None:
    music = tmp_path / "Musique"
    write(music, "Artiste/Album/01 - Titre.flac")
    write(music, "Artiste/Album/02 - Titre.ogg")
    write(music, "clip.mkv")
    source = add_local_source(session, music, ContentType.MUSIC)

    scan_source(session, source.id)

    media = all_media(session)
    assert set(media) == {"Artiste/Album/01 - Titre.flac", "Artiste/Album/02 - Titre.ogg"}
    assert {m.kind for m in media.values()} == {MediaKind.AUDIO}


def test_empty_source(session: Session, source: Source) -> None:
    report = scan_source(session, source.id)
    assert (report.added, report.unchanged) == ([], 0)


def test_known_files_are_not_added_twice(session: Session, source: Source, films: Path) -> None:
    write(films, "a.mkv")
    scan_source(session, source.id)
    write(films, "b.mkv", b"other")

    report = scan_source(session, source.id)

    assert report.added == [all_media(session)["b.mkv"].id]
    assert report.unchanged == 1
    assert set(all_media(session)) == {"a.mkv", "b.mkv"}


def test_unavailable_source_keeps_its_media(session: Session, source: Source, films: Path) -> None:
    write(films, "a.mkv")
    scan_source(session, source.id)
    (films / "a.mkv").unlink()
    films.rmdir()  # Disque débranché, dossier renommé…

    with pytest.raises(SourceUnavailableError, match="inaccessible") as error:
        scan_source(session, source.id)

    assert "Films" in str(error.value)
    assert all_media(session)["a.mkv"].status is MediaStatus.PRESENT


# --- Erreurs ------------------------------------------------------------------------------


def test_unknown_source_raises(session: Session) -> None:
    with pytest.raises(SourceNotFoundError):
        scan_source(session, 999)


def test_smb_source_is_not_supported_yet(session: Session) -> None:
    smb = Source(
        name="NAS", kind=SourceKind.SMB, content_type=ContentType.MOVIES, uri="smb://nas/films"
    )
    session.add(smb)
    session.flush()

    with pytest.raises(UnsupportedSourceKindError):
        scan_source(session, smb.id)
