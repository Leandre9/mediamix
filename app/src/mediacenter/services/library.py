"""Service de la médiathèque : point d'entrée de l'interface et de l'API pour les sources."""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Concatenate

from sqlalchemy.orm import Session, sessionmaker

from mediacenter.events import EventBus
from mediacenter.library import scanner, sources
from mediacenter.library.errors import LibraryError
from mediacenter.library.models import ContentType, Source
from mediacenter.library.scanner import (
    ScanFailed,
    ScanFinished,
    ScanProgress,
    ScanReport,
    ScanStarted,
)


@dataclass(frozen=True)
class ScanSummary:
    """Bilan du scan de toutes les sources actives."""

    reports: list[ScanReport]
    # Sources qui n'ont pas pu être scannées (inaccessibles…), avec un message lisible.
    errors: list[LibraryError]


class LibraryService:
    """Façade de la médiathèque.

    Chaque appel ouvre sa propre session dans un thread de travail : le disque et la base
    ne bloquent jamais la boucle Qt / asyncio (règle de l'ADR 003). La transaction est
    validée si l'appel réussit et annulée s'il lève une erreur (``LibraryError``).

    Les scans publient leur avancement sur le bus d'événements (``ScanStarted``,
    ``ScanProgress``, ``ScanFinished``, ``ScanFailed``) et passent l'un après l'autre.
    """

    def __init__(self, session_factory: sessionmaker[Session], bus: EventBus | None = None) -> None:
        self._session_factory = session_factory
        self._bus = bus or EventBus()
        self._scan_lock = asyncio.Lock()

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

    async def scan_source(self, source_id: int) -> ScanReport:
        """Scanne une source : complet la première fois, incrémental ensuite.

        Lève une ``LibraryError`` (source inconnue ou inaccessible) après avoir publié
        ``ScanFailed``.
        """
        loop = asyncio.get_running_loop()

        def on_progress(files_found: int) -> None:
            # Appelée depuis le thread du scan : l'événement est publié sur la boucle.
            loop.call_soon_threadsafe(self._bus.publish, ScanProgress(source_id, files_found))

        async with self._scan_lock:
            self._bus.publish(ScanStarted(source_id))
            try:
                report = await self._run(scanner.scan_source, source_id, on_progress)
            except LibraryError as error:
                self._bus.publish(ScanFailed(source_id, str(error)))
                raise
            self._bus.publish(ScanFinished(report))
            return report

    async def scan_all(self) -> ScanSummary:
        """Scanne toutes les sources actives.

        Chaque source a sa propre transaction : une source inaccessible est signalée dans
        ``errors`` sans empêcher le scan des autres.
        """
        all_sources = await self.list_sources()
        reports: list[ScanReport] = []
        errors: list[LibraryError] = []
        for source in all_sources:
            if not source.enabled:
                continue
            try:
                reports.append(await self.scan_source(source.id))
            except LibraryError as error:
                errors.append(error)
        return ScanSummary(reports, errors)

    async def _run[**P, T](
        self, func: Callable[Concatenate[Session, P], T], *args: P.args, **kwargs: P.kwargs
    ) -> T:
        def call() -> T:
            with self._session_factory.begin() as session:
                return func(session, *args, **kwargs)

        return await asyncio.to_thread(call)
