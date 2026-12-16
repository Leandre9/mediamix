from datetime import datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from mediacenter.library.errors import LibraryError, MediaNotFoundError
from mediacenter.library.models import (
    ContentType,
    Media,
    MediaKind,
    PlaybackPosition,
    Source,
    SourceKind,
)
from mediacenter.library.progress import (
    MIN_RESUME_S,
    WATCHED_RATIO,
    resume_position,
    resume_positions,
    save_position,
)


def add_media(session: Session, path: str = "film.mkv") -> Media:
    """Crée un média de test rattaché à une source locale."""
    source = session.scalar(select(Source).where(Source.uri == "/srv/films"))
    if source is None:
        source = Source(
            name="Films",
            kind=SourceKind.LOCAL,
            content_type=ContentType.MOVIES,
            uri="/srv/films",
        )
        session.add(source)
    media = Media(source=source, path=path, kind=MediaKind.VIDEO, size=1, mtime_ns=1)
    session.add(media)
    session.flush()
    return media


def test_create_and_update_position_updates_timestamp(session: Session) -> None:
    media = add_media(session)
    assert resume_position(session, media.id) is None

    assert save_position(session, media.id, 120.0, 3600.0) is False
    assert resume_position(session, media.id) == 120.0
    assert media.watched is False

    entry = session.get(PlaybackPosition, media.id)
    assert entry is not None
    assert entry.position_s == 120.0
    assert entry.duration_s == 3600.0
    assert isinstance(entry.updated_at, datetime)

    earlier = entry.updated_at - timedelta(seconds=10)
    entry.updated_at = earlier
    session.flush()

    assert save_position(session, media.id, 450.0, 3600.0) is False
    assert resume_position(session, media.id) == 450.0
    assert entry.updated_at > earlier


def test_below_min_resume_does_not_save_and_clears_existing(session: Session) -> None:
    media = add_media(session)

    assert save_position(session, media.id, MIN_RESUME_S - 0.5, 1200.0) is False
    assert resume_position(session, media.id) is None
    assert media.watched is False

    assert save_position(session, media.id, MIN_RESUME_S, 1200.0) is False
    assert resume_position(session, media.id) == MIN_RESUME_S

    assert save_position(session, media.id, 3.0, 1200.0) is False
    assert resume_position(session, media.id) is None
    assert session.get(PlaybackPosition, media.id) is None
    assert media.watched is False


def test_past_watched_ratio_marks_watched_and_clears_position(session: Session) -> None:
    media = add_media(session)
    assert save_position(session, media.id, 300.0, 1000.0) is False
    assert resume_position(session, media.id) == 300.0

    assert save_position(session, media.id, WATCHED_RATIO * 1000.0, 1000.0) is True
    assert media.watched is True
    assert resume_position(session, media.id) is None
    assert session.get(PlaybackPosition, media.id) is None


def test_unknown_duration_never_marks_watched(session: Session) -> None:
    media = add_media(session)

    assert save_position(session, media.id, 7200.0, None) is False
    assert media.watched is False
    assert resume_position(session, media.id) == 7200.0

    entry = session.get(PlaybackPosition, media.id)
    assert entry is not None
    assert entry.duration_s is None


def test_resume_positions_for_multiple_media(session: Session) -> None:
    first = add_media(session, "a.mkv")
    second = add_media(session, "b.mkv")
    third = add_media(session, "c.mkv")

    save_position(session, first.id, 45.0, 600.0)
    save_position(session, second.id, 210.5, 600.0)

    positions = resume_positions(session, [first.id, second.id, third.id, 9999])
    assert positions == {first.id: 45.0, second.id: 210.5}
    assert resume_positions(session, []) == {}


def test_unknown_media_raises_error(session: Session) -> None:
    assert issubclass(MediaNotFoundError, LibraryError)

    with pytest.raises(MediaNotFoundError, match="999") as error:
        save_position(session, 999, 60.0, 300.0)
    assert error.value.media_id == 999
