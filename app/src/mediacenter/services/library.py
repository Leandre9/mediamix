"""Service de la médiathèque : point d'entrée de l'interface et de l'API pour les sources."""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Concatenate

from sqlalchemy.orm import Session, sessionmaker

from mediacenter.library import sources
from mediacenter.library.models import ContentType, Source


class LibraryService:
    """Façade de la médiathèque.

    Chaque appel ouvre sa propre session dans un thread de travail : le disque et la base
    ne bloquent jamais la boucle Qt / asyncio (règle de l'ADR 003). La transaction est
    validée si l'appel réussit et annulée s'il lève une erreur (``LibraryError``).
    """

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    async def add_source(
        self, path: Path | str, content_type: ContentType, name: str | None = None
    ) -> Source:
        """Ajoute un dossier local comme source de films, de séries ou de musique."""
        return await self._run(sources.add_local_source, path, content_type, name)

    async def list_sources(self, content_type: ContentType | None = None) -> list[Source]:
        """Liste les sources, éventuellement filtrées par type de contenu."""
        return await self._run(sources.list_sources, content_type)

    async def remove_source(self, source_id: int) -> None:
        """Supprime une source et les médias qu'elle contient."""
        await self._run(sources.remove_source, source_id)

    async def _run[**P, T](
        self, func: Callable[Concatenate[Session, P], T], *args: P.args, **kwargs: P.kwargs
    ) -> T:
        def call() -> T:
            with self._session_factory.begin() as session:
                return func(session, *args, **kwargs)

        return await asyncio.to_thread(call)
