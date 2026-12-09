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
