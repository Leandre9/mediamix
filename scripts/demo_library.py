#!/usr/bin/env python3
"""Télécharge la médiathèque de démonstration de MediaMix : films, série et musique libres.

Tous les médias sont sous licence libre (Creative Commons) ou dans le domaine public. Leur
licence et l'attribution demandée sont écrites à côté de chaque fichier
(``<fichier>.license.txt``) et récapitulées dans ``ATTRIBUTIONS.md``.

Les noms de fichiers sont choisis exprès variés (points, tirets bas, année entre
parenthèses ou crochets, tags de release, casse, ``S01E02``, ``1x02``, dossier de saison)
pour montrer la reconnaissance des noms.

Usage :
    python3 scripts/demo_library.py                # tout, dans media/demo
    python3 scripts/demo_library.py --only films   # seulement les films
    python3 scripts/demo_library.py --dry-run      # liste sans télécharger

Puis :
    uv run mediacenter --add-movies media/demo/Films --add-shows media/demo/Series \\
        --add-music media/demo/Musique --scan

Bibliothèque standard uniquement : le script tourne sans l'environnement de l'application.
"""

import argparse
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DEST = ROOT / "media" / "demo"
USER_AGENT = "MediaMix-demo/0.1"
TIMEOUT_S = 60
CHUNK = 1 << 20
# Wikimedia limite le débit des requêtes (HTTP 429) : on attend puis on réessaie.
RETRIES = 4
RETRY_DELAY_S = 10

CATEGORIES = ("films", "series", "music")
FOLDERS = {"films": "Films", "series": "Series", "music": "Musique"}

CC_BY_25 = ("CC BY 2.5", "https://creativecommons.org/licenses/by/2.5/")
CC_BY_30 = ("CC BY 3.0", "https://creativecommons.org/licenses/by/3.0/")
CC_BY_SA_30 = ("CC BY-SA 3.0", "https://creativecommons.org/licenses/by-sa/3.0/")
CC_BY_ND_30 = ("CC BY-ND 3.0", "https://creativecommons.org/licenses/by-nd/3.0/")
CC_BY_40 = ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/")
CC0 = ("CC0 1.0", "https://creativecommons.org/publicdomain/zero/1.0/")
PUBLIC_DOMAIN = ("Domaine public", "https://creativecommons.org/publicdomain/mark/1.0/")

COMMONS = "https://upload.wikimedia.org/wikipedia/commons"
BLENDER = "https://download.blender.org"
ED_MUSIC = f"{BLENDER}/ED"
TOS_OST = f"{BLENDER}/demo/movies/ToS/Tears-Of-Steel-OST"


@dataclass(frozen=True)
class DemoMedia:
    """Un média de la démo : où le ranger, où le trouver, et sous quelle licence."""

    category: str
    # Chemin relatif au dossier de la catégorie, séparateur « / ».
    path: str
    url: str
    title: str
    author: str
    license: tuple[str, str]
    # Page qui décrit l'œuvre et sa licence.
    source_page: str
    size_mb: int


def _commons_480p(path: str) -> str:
    """Transcodage 480p (VP9) d'une vidéo de Wikimedia Commons, bien plus léger que l'original."""
    name = path.rsplit("/", 1)[-1]
    return f"{COMMONS}/transcoded/{path}/{name}.480p.vp9.webm"


def _commons_page(name: str) -> str:
    return f"https://commons.wikimedia.org/wiki/File:{name}"


FILMS = [
    DemoMedia(
        "films",
        "Big.Buck.Bunny.2008.480p.WEBRip.VP9.webm",
        _commons_480p("c/c0/Big_Buck_Bunny_4K.webm"),
        "Big Buck Bunny",
        "Blender Foundation (www.bigbuckbunny.org)",
        CC_BY_30,
        _commons_page("Big_Buck_Bunny_4K.webm"),
        96,
    ),
    DemoMedia(
        "films",
        "Sintel/sintel (2010).webm",
        _commons_480p("f/f1/Sintel_movie_4K.webm"),
        "Sintel",
        "Blender Foundation, Durian Open Movie Project (www.sintel.org)",
        CC_BY_30,
        _commons_page("Sintel_movie_4K.webm"),
        70,
    ),
    DemoMedia(
        "films",
        "Elephants Dream.mov",
        f"{BLENDER}/ED/elephantsdream-480-h264-st-aac.mov",
        "Elephants Dream",
        "Orange Open Movie Project, Blender Foundation (www.elephantsdream.org)",
        CC_BY_25,
        "https://orange.blender.org/",
        103,
    ),
    DemoMedia(
        "films",
        "Tears_of_Steel-2012-480p.webm",
        _commons_480p("1/10/Tears_of_Steel_in_4k_-_Official_Blender_Foundation_release.webm"),
        "Tears of Steel",
        "Blender Foundation, Mango Open Movie Project (mango.blender.org)",
        CC_BY_30,
        _commons_page("Tears_of_Steel_in_4k_-_Official_Blender_Foundation_release.webm"),
        91,
    ),
    DemoMedia(
        "films",
        "[Blender] Cosmos Laundromat - First Cycle [2015] MULTI.webm",
        _commons_480p(
            "3/36/Cosmos_Laundromat_-_First_Cycle_-_Official_Blender_Foundation_release.webm"
        ),
        "Cosmos Laundromat: First Cycle",
        "Blender Institute, Gooseberry Open Movie Project (gooseberry.blender.org)",
        CC_BY_SA_30,
        _commons_page("Cosmos_Laundromat_-_First_Cycle_-_Official_Blender_Foundation_release.webm"),
        82,
    ),
    DemoMedia(
        "films",
        "SPRING.2019.480p.webm",
        _commons_480p("a/a5/Spring_-_Blender_Open_Movie.webm"),
        "Spring",
        "Andy Goralczyk, Blender Animation Studio",
        CC_BY_40,
        _commons_page("Spring_-_Blender_Open_Movie.webm"),
        33,
    ),
]

CAMINANDES = "Pablo Vazquez, Beorn Leonard, Francesco Siddi ; musique de Jan Morgenstern"
SERIES = [
    DemoMedia(
        "series",
        "Caminandes/Season 1/Caminandes.S01E01.Llama.Drama.ogv",
        f"{COMMONS}/d/d0/Caminandes-_Llama_Drama_-_Short_Movie.ogv",
        "Caminandes, épisode 1 : Llama Drama",
        CAMINANDES,
        CC_BY_30,
        _commons_page("Caminandes-_Llama_Drama_-_Short_Movie.ogv"),
        31,
    ),
    DemoMedia(
        "series",
        "Caminandes/Season 1/caminandes 1x02 gran dillama.webm",
        f"{COMMONS}/7/7c/Caminandes_-_Gran_Dillama_-_Blender_Foundation%27s_new_Open_Movie.webm",
        "Caminandes, épisode 2 : Gran Dillama",
        CAMINANDES,
        CC_BY_SA_30,
        _commons_page("Caminandes_-_Gran_Dillama_-_Blender_Foundation's_new_Open_Movie.webm"),
        43,
    ),
    DemoMedia(
        "series",
        "Caminandes/Season 1/03 - Llamigos.webm",
        f"{COMMONS}/a/ab/Caminandes_3_-_Llamigos_-_Blender_Animated_Short.webm",
        "Caminandes, épisode 3 : Llamigos",
        CAMINANDES,
        CC_BY_30,
        _commons_page("Caminandes_3_-_Llamigos_-_Blender_Animated_Short.webm"),
        60,
    ),
]


def _music(
    path: str, url: str, title: str, author: str, lic: tuple[str, str], page: str, mb: int
) -> DemoMedia:
    return DemoMedia("music", path, url, title, author, lic, page, mb)


ED_ALBUM = "Jan Morgenstern/Elephants Dream (Original Soundtrack)"
ED_TRACKS = [
    ("1-TheWires.mp3", "The Wires"),
    ("2-TypewriterDance.mp3", "Typewriter Dance"),
    ("3-TheSafestPlace.mp3", "The Safest Place"),
    ("4-EmoCreates.mp3", "Emo Creates"),
    ("5-EndTitle.mp3", "End Title"),
    ("6-TeaserMusic.mp3", "Teaser Music"),
    ("7-Ambience.mp3", "Ambience"),
]
TOS_ALBUM = "Joram Letwory/Tears of Steel (Original Soundtrack)"
TOS_TRACKS = [
    ("01%2040%20years%20later.mp3", "40 Years Later"),
    ("02%20The%20dome.mp3", "The Dome"),
    ("03%20The%20battle.mp3", "The Battle"),
    ("04%20End%20credits.mp3", "End Credits"),
]
DVORAK = "Antonin_Dvorak_-_symphony_no._9_in_e_minor_%27from_the_new_world%27%2C_op._95_-_"
DVORAK_TRACKS = [
    (f"5/5c/{DVORAK}i._adagio_-_allegro_molto.ogg", "I. Adagio – Allegro molto", 13),
    (f"c/c3/{DVORAK}ii._largo.ogg", "II. Largo", 15),
    (f"b/bd/{DVORAK}iii._molto_vivace.ogg", "III. Molto vivace", 11),
    (f"1/17/{DVORAK}iv._allegro_con_fuoco.ogg", "IV. Allegro con fuoco", 15),
]
ALBINONI = "Albinoni%2C_Concerto_for_Oboe_and_Strings_No._2_in_D_minor%2C_Op._9%2C_"
ALBINONI_TRACKS = [
    (f"0/0c/{ALBINONI}I._Allegro_e_con_presto.ogg", "I. Allegro e con presto", 4),
    (f"d/da/{ALBINONI}II._Adagio.ogg", "II. Adagio", 5),
    (f"3/38/{ALBINONI}III._Allegro.ogg", "III. Allegro", 4),
]
MENDELSSOHN = "A_Midsummer_Night%27s_Dream_Op._61_"
MENDELSSOHN_TRACKS = [
    (f"b/b0/{MENDELSSOHN}Overture_%28Mendelssohn%29_European_Archive.ogg", "Overture", 20),
    (f"7/71/{MENDELSSOHN}Scherzo_%28Mendelssohn%29_European_Archive.ogg", "Scherzo", 8),
    (
        f"2/2e/{MENDELSSOHN}Song_with_choir_%28Mendelssohn%29_European_Archive.ogg",
        "Song with Choir",
        7,
    ),
    (
        f"4/4f/{MENDELSSOHN}Dance_of_Clowns_%28Mendelssohn%29_European_Archive.ogg",
        "Dance of Clowns",
        3,
    ),
    (f"c/cb/{MENDELSSOHN}Wedding_March_%28Mendelssohn%29_European_Archive.ogg", "Wedding March", 8),
]


def _commons_audio_page(url_path: str) -> str:
    return _commons_page(url_path.split("/", 2)[2])


MUSIC = (
    [
        _music(
            f"{ED_ALBUM}/{n:02d} - {title}.mp3",
            f"{ED_MUSIC}/{name}",
            title,
            "Jan Morgenstern, Orange Open Movie Project",
            CC_BY_25,
            "https://orange.blender.org/",
            2,
        )
        for n, (name, title) in enumerate(ED_TRACKS, start=1)
    ]
    + [
        _music(
            f"{TOS_ALBUM}/{n:02d} - {title}.mp3",
            f"{TOS_OST}/{name}",
            title,
            "(C) Joram Letwory - www.tearsofsteel.org",
            CC_BY_ND_30,
            f"{TOS_OST}/copyright.txt",
            3,
        )
        for n, (name, title) in enumerate(TOS_TRACKS, start=1)
    ]
    + [
        _music(
            f"Antonin Dvorak/Symphony No. 9 From the New World/{n:02d} - {title}.ogg",
            f"{COMMONS}/{path}",
            f"Symphonie n° 9 « Du Nouveau Monde », {title}",
            "Antonín Dvořák, enregistrement Musopen",
            PUBLIC_DOMAIN,
            _commons_audio_page(path),
            mb,
        )
        for n, (path, title, mb) in enumerate(DVORAK_TRACKS, start=1)
    ]
    + [
        _music(
            f"Tomaso Albinoni/Oboe Concerto Op. 9 No. 2/{n:02d} - {title}.ogg",
            f"{COMMONS}/{path}",
            f"Concerto pour hautbois op. 9 n° 2, {title}",
            "Tomaso Albinoni, enregistrement Musopen",
            CC0,
            _commons_audio_page(path),
            mb,
        )
        for n, (path, title, mb) in enumerate(ALBINONI_TRACKS, start=1)
    ]
    + [
        _music(
            f"Felix Mendelssohn/A Midsummer Night's Dream Op. 61/{n:02d} - {title}.ogg",
            f"{COMMONS}/{path}",
            f"Le Songe d'une nuit d'été, op. 61, {title}",
            "Felix Mendelssohn, enregistrement European Archive",
            PUBLIC_DOMAIN,
            _commons_audio_page(path),
            mb,
        )
        for n, (path, title, mb) in enumerate(MENDELSSOHN_TRACKS, start=1)
    ]
)

MEDIA: list[DemoMedia] = FILMS + SERIES + MUSIC


def destination(dest: Path, media: DemoMedia) -> Path:
    return dest / FOLDERS[media.category] / media.path


def license_text(media: DemoMedia) -> str:
    """Contenu du fichier ``.license.txt`` écrit à côté du média."""
    name, url = media.license
    return (
        f"Titre : {media.title}\n"
        f"Auteur : {media.author}\n"
        f"Licence : {name} ({url})\n"
        f"Source : {media.url}\n"
        f"Page de l'œuvre : {media.source_page}\n"
        "\n"
        f"Attribution : « {media.title} », {media.author}, {name}.\n"
    )


def attributions(media_list: list[DemoMedia]) -> str:
    """Récapitulatif des licences, au format Markdown."""
    lines = [
        "# Attributions de la médiathèque de démonstration",
        "",
        "Médias téléchargés par `scripts/demo_library.py`, utilisés sans modification.",
        "",
        "| Fichier | Œuvre | Auteur | Licence |",
        "|---|---|---|---|",
    ]
    for media in media_list:
        name, url = media.license
        lines.append(
            f"| `{FOLDERS[media.category]}/{media.path}` | [{media.title}]({media.source_page}) "
            f"| {media.author} | [{name}]({url}) |"
        )
    return "\n".join(lines) + "\n"


def download(url: str, target: Path) -> None:
    """Télécharge ``url`` dans ``target`` via un fichier ``.part``, renommé à la fin."""
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response, partial.open("wb") as out:
        total = int(response.headers.get("Content-Length") or 0)
        done = 0
        while chunk := response.read(CHUNK):
            out.write(chunk)
            done += len(chunk)
            if total:
                print(f"\r  {done * 100 // total:3d} % de {total // 1_000_000} Mo", end="")
        print()
        if total and done != total:
            raise OSError(f"téléchargement incomplet ({done} octets sur {total})")
    partial.replace(target)


def fetch(media: DemoMedia, dest: Path) -> None:
    """Télécharge un média s'il n'est pas déjà là, puis écrit sa licence."""
    target = destination(dest, media)
    if target.exists():
        print(f"Déjà présent : {target.relative_to(dest)}")
    else:
        print(f"Téléchargement : {target.relative_to(dest)}")
        for attempt in range(1, RETRIES + 1):
            try:
                download(media.url, target)
                break
            except urllib.error.HTTPError as error:
                if error.code != 429 or attempt == RETRIES:
                    raise
                retry_after = error.headers.get("Retry-After", "")
                delay = int(retry_after) if retry_after.isdigit() else RETRY_DELAY_S * attempt
                print(f"  serveur saturé, nouvel essai dans {delay} s")
                time.sleep(delay)
    target.with_name(target.name + ".license.txt").write_text(license_text(media))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Médiathèque de démonstration de MediaMix")
    parser.add_argument("--dest", type=Path, default=DEFAULT_DEST, help="dossier de destination")
    parser.add_argument("--only", choices=CATEGORIES, help="une seule catégorie")
    parser.add_argument("--dry-run", action="store_true", help="liste sans télécharger")
    args = parser.parse_args(argv)

    selected = [m for m in MEDIA if args.only in (None, m.category)]
    dest: Path = args.dest
    if args.dry_run:
        for media in selected:
            print(f"{media.size_mb:5d} Mo  {destination(dest, media)}")
        print(f"{len(selected)} médias, environ {sum(m.size_mb for m in selected)} Mo")
        return 0

    failures: list[tuple[DemoMedia, str]] = []
    for media in selected:
        try:
            fetch(media, dest)
        except (OSError, urllib.error.URLError) as error:
            print(f"  échec : {error}", file=sys.stderr)
            failures.append((media, str(error)))

    dest.mkdir(parents=True, exist_ok=True)
    (dest / "ATTRIBUTIONS.md").write_text(attributions(selected))
    if failures:
        print(f"\n{len(failures)} échec(s), relancez le script pour reprendre :", file=sys.stderr)
        for media, reason in failures:
            print(f"  - {media.path} : {reason}", file=sys.stderr)
        return 1
    print(f"\nMédiathèque prête dans {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
