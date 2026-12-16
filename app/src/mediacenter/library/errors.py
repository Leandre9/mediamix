"""Erreurs de la médiathèque, avec des messages lisibles par l'utilisateur."""

from pathlib import Path


class LibraryError(Exception):
    """Erreur de base de la médiathèque : les services et l'API peuvent l'attraper en une fois."""


class SourcePathNotFoundError(LibraryError):
    """Le dossier indiqué pour une source n'existe pas."""

    def __init__(self, path: Path) -> None:
        super().__init__(f"Le dossier « {path} » n'existe pas.")
        self.path = path


class SourcePathNotADirectoryError(LibraryError):
    """Le chemin indiqué pour une source existe, mais ce n'est pas un dossier."""

    def __init__(self, path: Path) -> None:
        super().__init__(f"« {path} » n'est pas un dossier.")
        self.path = path


class SourceAlreadyExistsError(LibraryError):
    """Le dossier est déjà enregistré comme source."""

    def __init__(self, path: Path) -> None:
        super().__init__(f"Le dossier « {path} » est déjà une source.")
        self.path = path


class SourceNotFoundError(LibraryError):
    """Aucune source ne porte cet identifiant."""

    def __init__(self, source_id: int) -> None:
        super().__init__(f"Aucune source avec l'identifiant {source_id}.")
        self.source_id = source_id


class MediaNotFoundError(LibraryError):
    """Aucun média ne porte cet identifiant."""

    def __init__(self, media_id: int) -> None:
        super().__init__(f"Aucun média avec l'identifiant {media_id}.")
        self.media_id = media_id


class SourceUnavailableError(LibraryError):
    """Le dossier d'une source est introuvable ou illisible au moment du scan.

    Les médias déjà connus sont conservés tels quels : la médiathèque reste consultable.
    """

    def __init__(self, name: str, uri: str) -> None:
        super().__init__(
            f"La source « {name} » est inaccessible ({uri}). Vérifiez que le dossier existe "
            "et que le disque ou le partage est bien connecté : les médias déjà connus "
            "restent disponibles."
        )
        self.name = name
        self.uri = uri


class UnsupportedSourceKindError(LibraryError):
    """Le scan ne sait pas encore lire ce type de source."""

    def __init__(self, kind: str) -> None:
        super().__init__(f"Le scan des sources de type « {kind} » n'est pas encore disponible.")
        self.kind = kind
