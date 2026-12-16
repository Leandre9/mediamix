"""Service de reprise de lecture : lecture et enregistrement hors du thread principal."""

import asyncio
from collections.abc import Callable
from typing import Concatenate

from sqlalchemy.orm import Session, sessionmaker

from mediacenter.library import progress


class ProgressService:
    """Enregistrement et consultation des positions de lecture.

    Chaque appel ouvre sa propre session dans un thread de travail afin de ne jamais
    bloquer la boucle asyncio. La transaction est validée si l'appel réussit et annulée
    s'il lève une erreur.
    """

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    async def save_position(
        self,
        media_id: int,
        position_s: float,
        duration_s: float | None = None,
    ) -> bool:
        """Enregistre la position d'un média et renvoie ``True`` s'il passe à « vu »."""
        return await self._run(progress.save_position, media_id, position_s, duration_s)

    async def resume_position(self, media_id: int) -> float | None:
        """Renvoie la position de reprise enregistrée (en secondes), ou ``None``."""
        return await self._run(progress.resume_position, media_id)

    async def _run[**P, T](
        self, func: Callable[Concatenate[Session, P], T], *args: P.args, **kwargs: P.kwargs
    ) -> T:
        def call() -> T:
            with self._session_factory.begin() as session:
                return func(session, *args, **kwargs)

        return await asyncio.to_thread(call)
