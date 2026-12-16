"""Reconnaissance des noms de fichiers vidéo : titre, année, saison, épisode.

Fonctions pures, sans disque ni base : elles ne lisent que le chemin relatif du fichier
dans sa source. Le résultat est une estimation, que l'enrichissement (TMDB) pourra
confirmer ou que l'utilisateur pourra corriger.

Règles, dans l'ordre :

1. **Épisode** si le nom contient ``S01E02`` (casse ignorée, séparateur facultatif entre
   saison et épisode) ou ``1x02``. Pour ``S01E01E02`` ou ``S01E01-E02``, seul le premier
   épisode est gardé. La série est le texte avant le marqueur ; s'il est vide, c'est le
   nom du dossier parent (en sautant les dossiers « Saison 1 », « Season 01 », « S01 »).
   Le texte après le marqueur, nettoyé, devient le titre de l'épisode.
2. **Épisode** aussi si le fichier est rangé dans un dossier de saison et que son nom
   commence par un numéro (``Saison 1/03 - Titre.mkv``, ``Season 2/E05.mkv``).
3. Sinon **film** : l'année est la dernière année plausible (1900–2099), nue ou entre
   parenthèses ou crochets, qui n'est pas en tête du nom (``2001.A.Space.Odyssey.1968``
   donne « 2001 A Space Odyssey », 1968). Le titre est le texte qui précède.

Dans tous les cas :

- les séparateurs ``.`` et ``_`` deviennent des espaces, ainsi que ``-`` quand le nom
  n'a pas d'autre séparateur ;
- tout ce qui suit le premier tag de release (résolution, codec, source, audio, langue,
  édition…) est retiré, ainsi que les groupes entre crochets ou accolades ;
- un titre tout en minuscules ou tout en majuscules est remis en casse de titre ; un
  titre à la casse mixte est gardé tel quel.
"""

import re
from dataclasses import dataclass
from pathlib import PurePosixPath


@dataclass(frozen=True)
class MovieGuess:
    """Film reconnu à partir du nom de fichier."""

    title: str
    year: int | None = None


@dataclass(frozen=True)
class EpisodeGuess:
    """Épisode de série reconnu à partir du nom de fichier ou de ses dossiers."""

    show: str
    season: int
    episode: int
    title: str | None = None


VideoGuess = MovieGuess | EpisodeGuess

# Tags de release : tout ce qui suit le premier d'entre eux est retiré du titre.
_RELEASE_TAGS = [
    # Résolution et qualité
    r"\d{3,4}p",
    r"4k",
    r"uhd",
    r"hdr(?:10)?(?:\+)?",
    r"dv",
    r"10 ?bits?",
    r"8 ?bits?",
    # Codecs vidéo
    r"[xh] ?26[45]",
    r"hevc",
    r"avc",
    r"xvid",
    r"divx",
    r"av1",
    r"vp9",
    # Sources
    r"blu ?ray",
    r"bd ?rip",
    r"br ?rip",
    r"bdremux",
    r"remux",
    r"web(?: ?dl)?",
    r"web ?rip",
    r"hd ?tv",
    r"hd ?rip",
    r"dvd ?rip",
    r"dvd(?:r|9|5)?",
    r"tv ?rip",
    r"ts ?rip",
    r"amzn",
    r"dsnp",
    # Audio
    r"aac(?: ?[257] ?[01])?",
    r"ac3",
    r"e ?ac3",
    r"dts(?: ?hd)?(?: ?ma)?",
    r"truehd",
    r"atmos",
    r"dd(?:p)?(?: ?[257] ?[01])?",
    r"flac",
    r"mp3",
    r"opus",
    r"[257] ?[01]",
    # Langues et sous-titres
    r"multi",
    r"vostfr",
    r"vost",
    r"vf(?:f|q|i)?",
    r"truefrench",
    r"french",
    r"subfrench",
    r"subbed",
    r"dubbed",
    # Éditions et autres
    r"proper",
    r"repack",
    r"extended",
    r"unrated",
    r"uncut",
    r"remastered",
    r"directors? cut",
    r"internal",
    r"integrale",
    r"intégrale",
]
_RELEASE_TAG = re.compile(
    r"(?:^|(?<=[\s(\[-]))(?:" + "|".join(_RELEASE_TAGS) + r")(?=$|[\s)\]-])",
    re.IGNORECASE,
)

# Groupes entre crochets ou accolades : [YTS], {tag}… (une année entre crochets est lue avant).
_BRACKETED = re.compile(r"\[[^\]]*\]|\{[^}]*\}")

# Année plausible, isolée : pas collée à un autre chiffre ni suivie de « p » (1080p…).
_YEAR = re.compile(r"(?<![0-9])((?:19|20)\d\d)(?![0-9]|p\b)")

# Marqueurs d'épisode.
_SXXEYY = re.compile(
    r"(?<![a-z0-9])s(\d{1,2})[\s._-]*e(\d{1,3})(?:[\s._-]*-?[\s._-]*e\d{1,3})*(?![0-9])",
    re.IGNORECASE,
)
_NXNN = re.compile(r"(?<![a-z0-9])(\d{1,2})x(\d{2,3})(?![0-9])", re.IGNORECASE)

# Dossier de saison : « Saison 1 », « Season 01 », « S01 », « Saison_2 ».
_SEASON_FOLDER = re.compile(r"^(?:saison|season|series|s)[\s._-]*(\d{1,2})$", re.IGNORECASE)

# Fichier rangé dans un dossier de saison : « 03 », « E03 », « Episode 3 », « 03 - Titre ».
_EPISODE_ONLY = re.compile(
    r"^(?:e|ep|episode|épisode)?[\s._-]*(\d{1,3})(?![0-9])(.*)$", re.IGNORECASE
)

# Petits mots laissés en minuscules dans la casse de titre (sauf en tête).
_SMALL_WORDS = frozenset(
    {
        "a", "an", "and", "as", "at", "by", "for", "in", "of", "on", "or", "the", "to",
        "vs", "de", "des", "du", "en", "et", "la", "le", "les", "un", "une", "aux", "au",
    }
)  # fmt: skip


def guess_video(path: str | PurePosixPath) -> VideoGuess:
    """Devine ce que contient un fichier vidéo à partir de son chemin relatif.

    ``path`` est relatif à la racine de la source, avec « / » comme séparateur. Renvoie
    toujours une estimation : à défaut de mieux, un film dont le titre est le nom du
    fichier.
    """
    file = PurePosixPath(path)
    stem = file.stem
    folders = list(file.parent.parts) if file.parent != PurePosixPath(".") else []

    episode = _guess_marked_episode(stem, folders)
    if episode is not None:
        return episode

    episode = _guess_episode_in_season_folder(stem, folders)
    if episode is not None:
        return episode

    return _guess_movie(stem)


def _guess_marked_episode(stem: str, folders: list[str]) -> EpisodeGuess | None:
    """Épisode avec un marqueur ``S01E02`` ou ``1x02`` dans le nom du fichier."""
    match = _SXXEYY.search(stem) or _NXNN.search(stem)
    if match is None:
        return None

    show = _clean_title(_strip_year(stem[: match.start()]))
    if not show:
        show = _show_from_folders(folders)
    title = _clean_title(stem[match.end() :]) or None
    return EpisodeGuess(
        show=show, season=int(match.group(1)), episode=int(match.group(2)), title=title
    )


def _guess_episode_in_season_folder(stem: str, folders: list[str]) -> EpisodeGuess | None:
    """Fichier numéroté rangé dans un dossier « Saison N »."""
    if not folders:
        return None
    season = _SEASON_FOLDER.match(_normalize(folders[-1]))
    if season is None:
        return None
    match = _EPISODE_ONLY.match(_normalize(stem))
    if match is None:
        return None

    title = _clean_title(match.group(2)) or None
    return EpisodeGuess(
        show=_show_from_folders(folders),
        season=int(season.group(1)),
        episode=int(match.group(1)),
        title=title,
    )


def _guess_movie(stem: str) -> MovieGuess:
    """Film : titre et, si possible, année."""
    text = _normalize(stem)

    # Les années en tête ne comptent pas : « 2001 A Space Odyssey 1968 », « 1917 (2019) ».
    years = [m for m in _YEAR.finditer(text) if text[: m.start()].strip(" ([-")]
    if years:
        # Dernière année avant les tags de release (« Film 2010 1080p x264 2CH »).
        masked = _BRACKETED.sub(lambda m: " " * len(m.group()), text)
        tag = _RELEASE_TAG.search(masked)
        limit = tag.start() if tag is not None else len(text)
        before = [m for m in years if m.start() < limit]
        year_match = before[-1] if before else years[0]
        title = _clean_title(text[: year_match.start()])
        if title:
            return MovieGuess(title=title, year=int(year_match.group(1)))

    title = _clean_title(text) or _normalize(stem) or stem
    return MovieGuess(title=_title_case(title))


def _normalize(text: str) -> str:
    """Remplace les séparateurs par des espaces."""
    text = text.replace("_", " ")
    text = text.replace(".", " ")
    if " " not in text.strip():
        text = text.replace("-", " ")
    return re.sub(r"\s+", " ", text).strip()


def _strip_year(text: str) -> str:
    """Retire une année en fin de nom de série : « Doctor Who 2005 » → « Doctor Who »."""
    normalized = _normalize(text)
    matches = list(_YEAR.finditer(normalized))
    match = matches[-1] if matches else None
    if match is not None and normalized[: match.start()].strip(" ([-"):
        tail = normalized[match.end() :].strip(" )]-")
        if not tail:
            return normalized[: match.start()]
    return normalized


def _clean_title(text: str) -> str:
    """Nettoie un fragment de nom : séparateurs, tags de release, groupes, casse."""
    text = _normalize(text)
    text = _BRACKETED.sub(" ", text)
    tag = _RELEASE_TAG.search(text)
    if tag is not None:
        text = text[: tag.start()]
    # Restes de séparateurs et de parenthèses vides en bord de titre.
    text = re.sub(r"\(\s*\)", " ", text)
    text = text.strip(" -–—()[]{}.,:;")
    text = re.sub(r"\s+", " ", text)
    return _title_case(text)


def _show_from_folders(folders: list[str]) -> str:
    """Nom de série : dossier parent le plus proche qui n'est pas un dossier de saison."""
    for folder in reversed(folders):
        if _SEASON_FOLDER.match(_normalize(folder)):
            continue
        show = _clean_title(_strip_year(folder))
        if show:
            return show
    return ""


def _title_case(text: str) -> str:
    """Casse de titre pour un texte tout en minuscules ou tout en majuscules."""
    if not text or not (text.islower() or text.isupper()):
        return text
    words = text.lower().split(" ")
    result = []
    for index, word in enumerate(words):
        if index > 0 and word in _SMALL_WORDS:
            result.append(word)
            continue
        # Élision : « d'amélie » → « d'Amélie » (« D'Amélie » en tête de titre).
        elision = re.match(r"^([dlj]['’])(.+)$", word)
        if elision is not None:
            prefix = elision.group(1) if index > 0 else elision.group(1).capitalize()
            result.append(prefix + _capitalize(elision.group(2)))
        else:
            result.append(_capitalize(word))
    return " ".join(result)


def _capitalize(word: str) -> str:
    """Met en majuscule la première lettre, et celle qui suit un tiret."""
    return re.sub(r"(^|-)(\w)", lambda m: m.group(1) + m.group(2).upper(), word)
