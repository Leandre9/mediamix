"""Liste des films de l'interface de salon : modèle QML et contrôleur de chargement."""

import asyncio
import logging
from typing import Any

from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QByteArray,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    Qt,
    QUrl,
    Signal,
    Slot,
)

from mediacenter.services.movies import MovieService, MovieSummary
from mediacenter.ui.playback import PlaybackController, Scheduler, format_time

log = logging.getLogger(__name__)

TitleRole = Qt.ItemDataRole.UserRole + 1
YearRole = Qt.ItemDataRole.UserRole + 2
PosterRole = Qt.ItemDataRole.UserRole + 3
AccessibleNameRole = Qt.ItemDataRole.UserRole + 4
ResumeRole = Qt.ItemDataRole.UserRole + 5


class MovieListModel(QAbstractListModel):
    """Films affichés par la grille QML."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._movies: list[MovieSummary] = []

    def set_movies(self, movies: list[MovieSummary]) -> None:
        self.beginResetModel()
        self._movies = list(movies)
        self.endResetModel()

    def movie(self, row: int) -> MovieSummary | None:
        return self._movies[row] if 0 <= row < len(self._movies) else None

    def rowCount(  # noqa: N802
        self,
        parent: QModelIndex | QPersistentModelIndex = QModelIndex(),  # noqa: B008
    ) -> int:
        return 0 if parent.isValid() else len(self._movies)

    def data(self, index: QModelIndex | QPersistentModelIndex, role: int = 0) -> Any:
        movie = self.movie(index.row()) if index.isValid() else None
        if movie is None:
            return None
        if role in (TitleRole, Qt.ItemDataRole.DisplayRole):
            return movie.title
        if role == YearRole:
            return str(movie.year) if movie.year else ""
        if role == PosterRole:
            return QUrl.fromLocalFile(movie.poster_path).toString() if movie.poster_path else ""
        if role == AccessibleNameRole:
            name = f"{movie.title}, {movie.year}" if movie.year else movie.title
            if movie.resume_s is not None:
                name += f", reprise à {format_time(movie.resume_s)}"
            return name
        if role == ResumeRole:
            return f"Reprendre à {format_time(movie.resume_s)}" if movie.resume_s else ""
        return None

    def roleNames(self) -> dict[int, QByteArray]:  # noqa: N802
        return {
            TitleRole: QByteArray(b"title"),
            YearRole: QByteArray(b"year"),
            PosterRole: QByteArray(b"poster"),
            AccessibleNameRole: QByteArray(b"accessibleName"),
            ResumeRole: QByteArray(b"resume"),
        }


class MovieLibraryController(QObject):
    """Charge les films depuis le service (hors du thread principal) et lance leur lecture."""

    loadingChanged = Signal()  # noqa: N815
    countChanged = Signal()  # noqa: N815
    errorChanged = Signal()  # noqa: N815

    def __init__(
        self,
        service: MovieService | None,
        playback: PlaybackController,
        schedule: Scheduler = asyncio.ensure_future,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._service = service
        self._playback = playback
        self._schedule = schedule
        self._model = MovieListModel(self)
        self._loading = False
        self._error = ""

    @Slot()
    def refresh(self) -> None:
        """Recharge la liste des films."""
        if self._service is None or self._loading:
            return
        self._set_loading(True)
        self._schedule(self._load(self._service))

    async def _load(self, service: MovieService) -> None:
        try:
            movies = await service.list_movies()
        except Exception as exc:  # base illisible : on l'affiche, l'interface reste utilisable
            log.exception("Lecture de la médiathèque impossible")
            self._set_error(f"Impossible de lire la médiathèque : {exc}")
        else:
            self._set_error("")
            self._model.set_movies(movies)
            self.countChanged.emit()
        finally:
            self._set_loading(False)

    @Slot(int)
    def play(self, row: int) -> None:
        """Lance le film de la ligne ``row``, là où il avait été arrêté s'il est entamé."""
        movie = self._model.movie(row)
        if movie is not None:
            self._playback.play(movie.uri, movie.title, movie.resume_s or 0.0, movie.media_id)

    def _get_model(self) -> MovieListModel:
        return self._model

    def _get_loading(self) -> bool:
        return self._loading

    def _get_count(self) -> int:
        return self._model.rowCount()

    def _get_error(self) -> str:
        return self._error

    model = Property(QObject, _get_model, constant=True)
    loading = Property(bool, _get_loading, notify=loadingChanged)
    count = Property(int, _get_count, notify=countChanged)
    errorMessage = Property(str, _get_error, notify=errorChanged)  # noqa: N815

    def _set_loading(self, loading: bool) -> None:
        if loading != self._loading:
            self._loading = loading
            self.loadingChanged.emit()

    def _set_error(self, message: str) -> None:
        if message != self._error:
            self._error = message
            self.errorChanged.emit()
