"""Reprise de lecture : enregistrement et consultation des positions en base.

Ces fonctions reçoivent une session et ne font pas de ``commit`` : c'est l'appelant
(le service) qui décide de valider la transaction.
"""

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from mediacenter.library.errors import MediaNotFoundError
from mediacenter.library.models import Media, PlaybackPosition, utcnow

# Au-delà de cette fraction de la durée totale, le média est considéré comme vu.
WATCHED_RATIO = 0.9

# En dessous de ce seuil (en secondes), on ne propose pas de reprendre : on repart du début.
MIN_RESUME_S = 10.0


def save_position(
    session: Session,
    media_id: int,
    position_s: float,
    duration_s: float | None = None,
) -> bool:
    """Enregistre la position de lecture d'un média.

    Renvoie ``True`` si le média passe à l'état « vu » (au-delà de ``WATCHED_RATIO`` de sa
    durée connue), auquel cas la position est supprimée pour repartir du début au prochain
    lancement. En dessous de ``MIN_RESUME_S``, toute position existante est supprimée sans
    marquer le média comme vu.
    """
    media = session.get(Media, media_id)
    if media is None:
        raise MediaNotFoundError(media_id)

    if duration_s is not None and duration_s > 0 and position_s >= WATCHED_RATIO * duration_s:
        media.watched = True
        if media.playback_position is not None:
            media.playback_position = None
        session.flush()
        return True

    if position_s < MIN_RESUME_S:
        if media.playback_position is not None:
            media.playback_position = None
        session.flush()
        return False

    now = utcnow()
    position = media.playback_position
    if position is None:
        media.playback_position = PlaybackPosition(
            position_s=position_s,
            duration_s=duration_s,
            updated_at=now,
        )
    else:
        position.position_s = position_s
        position.duration_s = duration_s
        position.updated_at = now
    session.flush()
    return False


def resume_position(session: Session, media_id: int) -> float | None:
    """Renvoie la position de reprise enregistrée (en secondes), ou ``None``."""
    return session.scalar(
        select(PlaybackPosition.position_s).where(PlaybackPosition.media_id == media_id)
    )


def resume_positions(session: Session, media_ids: Iterable[int]) -> dict[int, float]:
    """Renvoie les positions de reprise de plusieurs médias en une seule requête."""
    ids = set(media_ids)
    if not ids:
        return {}
    positions = session.scalars(select(PlaybackPosition).where(PlaybackPosition.media_id.in_(ids)))
    return {pos.media_id: pos.position_s for pos in positions}
