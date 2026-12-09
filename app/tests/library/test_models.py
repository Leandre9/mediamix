import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from mediacenter.library.models import (
    Album,
    Artist,
    ContentType,
    Episode,
    Media,
    MediaKind,
    MediaStatus,
    Movie,
    PlaybackPosition,
    Season,
    Series,
    Source,
    SourceKind,
    Track,
)


def make_source(session: Session, uri: str = "/srv/media") -> Source:
    source = Source(name="Films", kind=SourceKind.LOCAL, content_type=ContentType.MOVIES, uri=uri)
    session.add(source)
    session.flush()
    return source


def make_media(
    session: Session, source: Source, path: str, kind: MediaKind = MediaKind.VIDEO
) -> Media:
    media = Media(source=source, path=path, kind=kind, size=1_000, mtime_ns=1)
    session.add(media)
    session.flush()
    return media


def test_media_defaults(session: Session) -> None:
    media = make_media(session, make_source(session), "Sintel.2010.mkv")
    assert media.status is MediaStatus.PRESENT
    assert media.favorite is False
    assert media.watched is False
    assert media.added_at is not None


def test_same_path_twice_in_a_source_is_rejected(session: Session) -> None:
    source = make_source(session)
    make_media(session, source, "Sintel.2010.mkv")
    with pytest.raises(IntegrityError):
        make_media(session, source, "Sintel.2010.mkv")


def test_same_path_in_two_sources_is_allowed(session: Session) -> None:
    make_media(session, make_source(session, "/srv/a"), "Sintel.2010.mkv")
    make_media(session, make_source(session, "/srv/b"), "Sintel.2010.mkv")


def test_media_with_unknown_source_is_rejected(session: Session) -> None:
    session.add(Media(source_id=999, path="x.mkv", kind=MediaKind.VIDEO, size=1, mtime_ns=1))
    with pytest.raises(IntegrityError):
        session.flush()


def test_enums_are_stored_as_values(session: Session) -> None:
    make_media(session, make_source(session), "song.flac", MediaKind.AUDIO)
    session.commit()
    raw = session.connection().exec_driver_sql("SELECT kind, status FROM media").one()
    assert tuple(raw) == ("audio", "present")


def test_deleting_a_source_removes_its_media_and_movies(session: Session) -> None:
    source = make_source(session)
    media = make_media(session, source, "Sintel.2010.mkv")
    session.add(Movie(media=media, title="Sintel", year=2010, genres=["Animation"]))
    session.add(PlaybackPosition(media=media, position_s=42.0, duration_s=888.0))
    session.commit()

    # Suppression au niveau SQL pour vérifier les ON DELETE CASCADE, pas seulement l'ORM.
    session.connection().exec_driver_sql("DELETE FROM source")
    session.commit()

    assert session.scalars(select(Media)).all() == []
    assert session.scalars(select(Movie)).all() == []
    assert session.scalars(select(PlaybackPosition)).all() == []


def test_series_season_episode_hierarchy(session: Session) -> None:
    source = make_source(session)
    series = Series(title="Mini-série")
    season = Season(series=series, number=1)
    for number in (1, 2, 3):
        media = make_media(session, source, f"Mini.Serie.S01E0{number}.mkv")
        session.add(Episode(season=season, media=media, number=number))
    session.add(series)
    session.commit()

    stored = session.scalars(select(Series)).one()
    assert [ep.number for ep in stored.seasons[0].episodes] == [1, 2, 3]


def test_duplicate_season_number_is_rejected(session: Session) -> None:
    series = Series(title="Mini-série")
    session.add_all([Season(series=series, number=1), Season(series=series, number=1)])
    with pytest.raises(IntegrityError):
        session.flush()


def test_deleting_an_album_keeps_its_tracks(session: Session) -> None:
    media = make_media(session, make_source(session), "01 - Intro.flac", MediaKind.AUDIO)
    artist = Artist(name="Artiste CC")
    album = Album(title="Album CC", artist=artist)
    session.add(Track(media=media, album=album, artist=artist, title="Intro", track_number=1))
    session.commit()

    session.connection().exec_driver_sql("DELETE FROM album")
    session.commit()
    session.expire_all()

    track = session.scalars(select(Track)).one()
    assert track.album_id is None
    assert track.artist_id == artist.id


def test_playback_position_is_unique_per_media(session: Session) -> None:
    media = make_media(session, make_source(session), "Sintel.2010.mkv")
    session.add(PlaybackPosition(media_id=media.id, position_s=10.0))
    session.flush()
    session.expunge_all()
    session.add(PlaybackPosition(media_id=media.id, position_s=20.0))
    with pytest.raises(IntegrityError):
        session.flush()
