"""Détection des fichiers de sous-titres placés à côté d'une vidéo.

Pour ``Film.mkv``, sont retenus ``Film.srt`` puis les variantes avec une langue ou une
précision (``Film.fr.srt``, ``Film.en.forced.srt``…), sans tenir compte de la casse.
"""

from pathlib import Path
from urllib.parse import unquote, urlparse

SUBTITLE_EXTENSION = ".srt"


def local_path(uri: str) -> Path | None:
    """Chemin local désigné par ``uri`` (chemin ou URL ``file://``), ``None`` sinon."""
    parsed = urlparse(uri)
    if parsed.scheme == "file":
        return Path(unquote(parsed.path))
    if parsed.scheme == "" or (len(parsed.scheme) == 1 and uri[1:2] == ":"):
        return Path(uri)  # chemin simple (y compris « C:\\… »)
    return None


def find_external_subtitles(uri: str) -> list[str]:
    """Fichiers ``.srt`` voisins de la vidéo ``uri``, le nom exact d'abord.

    Les médias distants (``smb://``, ``http://``…) et les dossiers illisibles donnent une
    liste vide : l'absence de sous-titres externes n'empêche jamais la lecture.
    """
    video = local_path(uri)
    if video is None:
        return []
    stem = video.stem.casefold()
    exact: list[str] = []
    variants: list[str] = []
    try:
        entries = sorted(video.parent.iterdir())
    except OSError:
        return []
    for entry in entries:
        name = entry.name.casefold()
        if not name.endswith(SUBTITLE_EXTENSION) or not entry.is_file():
            continue
        base = name.removesuffix(SUBTITLE_EXTENSION)
        if base == stem:
            exact.append(str(entry))
        elif base.startswith(stem + "."):
            variants.append(str(entry))
    return exact + variants


def subtitle_language(subtitle: str, video_uri: str) -> str | None:
    """Code de langue indiqué dans le nom du fichier : ``fr`` pour ``Film.fr.srt``."""
    video = local_path(video_uri)
    if video is None:
        return None
    name = Path(subtitle).name.casefold().removesuffix(SUBTITLE_EXTENSION)
    suffix = name.removeprefix(video.stem.casefold() + ".")
    if suffix == name:
        return None
    code = suffix.split(".")[0]
    return code if code.isalpha() and len(code) in (2, 3) else None
