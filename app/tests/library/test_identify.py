from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from mediacenter.library.identify import identify_media
from mediacenter.library.models import ContentType, Episode, Movie, Series
from mediacenter.library.scanner import scan_source
from mediacenter.library.sources import add_local_source


def write(root: Path, relative: str) -> None:
    file = root / relative
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(b"data")


def test_scan_of_a_movie_source_creates_movies(session: Session, tmp_path: Path) -> None:
    films = tmp_path / "Films"
    write(films, "Big.Buck.Bunny.2008.1080p.mkv")
    write(films, "Sintel/sintel (2010).mp4")
    write(films, "Elephants Dream.mkv")
    source = add_local_source(session, films, ContentType.MOVIES)

    report = scan_source(session, source.id)

    movies = {(m.title, m.year) for m in session.scalars(select(Movie))}
    assert movies == {("Big Buck Bunny", 2008), ("Sintel", 2010), ("Elephants Dream", None)}
    assert report.identified == 3


def test_scan_of_a_show_source_creates_series_seasons_and_episodes(
    session: Session, tmp_path: Path
) -> None:
    shows = tmp_path / "Séries"
    write(shows, "Caminandes/Season 1/Caminandes.S01E01.Llama.Drama.webm")
    write(shows, "Caminandes/Season 1/caminandes 1x02 gran dillama.webm")
    write(shows, "Caminandes/Season 1/03 - Llamigos.webm")
    write(shows, "Other Show/S02E05.mkv")
    source = add_local_source(session, shows, ContentType.SHOWS)

    scan_source(session, source.id)

    series = {s.title: s for s in session.scalars(select(Series))}
    assert set(series) == {"Caminandes", "Other Show"}
    (season,) = series["Caminandes"].seasons
    assert season.number == 1
    assert sorted((e.number, e.title) for e in season.episodes) == [
        (1, "Llama Drama"),
        (2, "Gran Dillama"),
        (3, "Llamigos"),
    ]
    assert [s.number for s in series["Other Show"].seasons] == [2]


def test_media_are_identified_only_once(session: Session, tmp_path: Path) -> None:
    films = tmp_path / "Films"
    write(films, "Sintel (2010).mkv")
    source = add_local_source(session, films, ContentType.MOVIES)
    report = scan_source(session, source.id)

    assert identify_media(session, report.added) == 0
    assert len(session.scalars(select(Movie)).all()) == 1


def test_audio_files_are_not_identified(session: Session, tmp_path: Path) -> None:
    music = tmp_path / "Musique"
    write(music, "Artiste/Album/01 - Titre.flac")
    source = add_local_source(session, music, ContentType.MUSIC)

    report = scan_source(session, source.id)

    assert report.identified == 0
    assert session.scalars(select(Movie)).all() == []
    assert session.scalars(select(Episode)).all() == []
