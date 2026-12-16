"""Libellés des pistes audio et sous-titres, tels qu'affichés et lus par le lecteur d'écran."""

from typing import Any

from mediacenter.player import Track

SUBTITLES_OFF_ID = -1
"""Identifiant du choix « Désactivés » dans le menu des sous-titres."""

# Codes ISO 639-1 et 639-2 les plus courants dans les fichiers vidéo.
LANGUAGE_NAMES = {
    "fr": "Français",
    "fre": "Français",
    "fra": "Français",
    "en": "Anglais",
    "eng": "Anglais",
    "de": "Allemand",
    "ger": "Allemand",
    "deu": "Allemand",
    "es": "Espagnol",
    "spa": "Espagnol",
    "it": "Italien",
    "ita": "Italien",
    "pt": "Portugais",
    "por": "Portugais",
    "nl": "Néerlandais",
    "dut": "Néerlandais",
    "nld": "Néerlandais",
    "ru": "Russe",
    "rus": "Russe",
    "ja": "Japonais",
    "jpn": "Japonais",
    "zh": "Chinois",
    "chi": "Chinois",
    "zho": "Chinois",
    "ko": "Coréen",
    "kor": "Coréen",
    "ar": "Arabe",
    "ara": "Arabe",
}

# Noms de codecs de libmpv peu parlants à l'écran.
CODEC_NAMES = {"subrip": "SRT", "ass": "ASS", "hdmv_pgs_subtitle": "PGS", "dvd_subtitle": "VobSub"}


def language_name(code: str | None) -> str | None:
    """Nom de la langue ``code`` en français ; le code lui-même s'il est inconnu."""
    if code is None or code.casefold() in {"und", "unk", "mis", "zxx"}:
        return None
    return LANGUAGE_NAMES.get(code.casefold(), code)


def track_label(track: Track, position: int) -> str:
    """Libellé d'une piste, ex. « Français — Commentaires (AAC) ».

    ``position`` (à partir de 1) sert de nom quand la langue est inconnue.
    """
    name = language_name(track.language) or f"Piste {position}"
    # Pour un fichier externe, libmpv met le nom du fichier en titre : on ne l'affiche pas.
    if track.title and not track.external and track.title.casefold() != name.casefold():
        name = f"{name} — {track.title}"
    details = [CODEC_NAMES.get(track.codec, track.codec.upper())] if track.codec else []
    if track.external:
        details.append("fichier externe")
    return f"{name} ({', '.join(details)})" if details else name


def track_choices(tracks: list[Track]) -> list[dict[str, Any]]:
    """Pistes sous la forme lue par le menu QML : ``id``, ``label``, ``selected``."""
    return [
        {"id": track.id, "label": track_label(track, index), "selected": track.selected}
        for index, track in enumerate(tracks, start=1)
    ]


def subtitle_choices(tracks: list[Track]) -> list[dict[str, Any]]:
    """Comme :func:`track_choices`, précédé du choix « Désactivés »."""
    off = {
        "id": SUBTITLES_OFF_ID,
        "label": "Désactivés",
        "selected": not any(t.selected for t in tracks),
    }
    return [off, *track_choices(tracks)]
