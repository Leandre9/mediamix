"""Bus d'événements : diffuse les changements d'état vers l'interface et l'API (ADR 003).

Le bus ne transporte que des notifications, jamais des commandes. Il ne dépend pas de Qt,
pour que l'API de contrôle puisse s'y abonner comme l'interface.

``publish`` s'appelle depuis le thread principal (celui de la boucle asyncio). Un travail
qui tourne dans un thread de travail passe par ``loop.call_soon_threadsafe(bus.publish, …)``
(voir ``LibraryService``).
"""

import logging
from collections import defaultdict
from collections.abc import Callable
from typing import Any

log = logging.getLogger(__name__)


class EventBus:
    """Abonnements par type d'événement (une classe, en général une dataclass)."""

    def __init__(self) -> None:
        self._subscribers: defaultdict[type, list[Callable[[Any], None]]] = defaultdict(list)

    def subscribe[E](
        self, event_type: type[E], callback: Callable[[E], None]
    ) -> Callable[[], None]:
        """Abonne ``callback`` aux événements de type ``event_type``.

        Renvoie une fonction qui annule l'abonnement.
        """
        self._subscribers[event_type].append(callback)

        def unsubscribe() -> None:
            callbacks = self._subscribers[event_type]
            if callback in callbacks:
                callbacks.remove(callback)

        return unsubscribe

    def publish(self, event: object) -> None:
        """Transmet ``event`` aux abonnés de son type.

        Un abonné qui lève une exception est journalisé sans empêcher les autres de
        recevoir l'événement.
        """
        for callback in list(self._subscribers[type(event)]):
            try:
                callback(event)
            except Exception:
                log.exception("Abonné en erreur pour %s", type(event).__name__)
