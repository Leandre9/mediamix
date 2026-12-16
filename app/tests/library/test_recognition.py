import pytest

from mediacenter.library.recognition import EpisodeGuess, MovieGuess, VideoGuess, guess_video


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        # Films : année nue, entre parenthèses ou entre crochets
        ("Big.Buck.Bunny.2008.1080p.mkv", MovieGuess("Big Buck Bunny", 2008)),
        ("sintel (2010).mp4", MovieGuess("Sintel", 2010)),
        ("Tears_of_Steel-2012-720p.webm", MovieGuess("Tears of Steel", 2012)),
        ("Cosmos Laundromat [2015].mkv", MovieGuess("Cosmos Laundromat", 2015)),
        ("Spring - 2019.mp4", MovieGuess("Spring", 2019)),
        ("Film.2010.1080p.mkv", MovieGuess("Film", 2010)),
        ("Film (2010).mp4", MovieGuess("Film", 2010)),
        # Sans année
        ("Elephants Dream.mkv", MovieGuess("Elephants Dream")),
        ("caminandes llamigos.webm", MovieGuess("Caminandes Llamigos")),
        # Année dans le titre
        ("2001.A.Space.Odyssey.1968.mkv", MovieGuess("2001 A Space Odyssey", 1968)),
        ("1917 (2019).mkv", MovieGuess("1917", 2019)),
        ("2012.mkv", MovieGuess("2012")),
        ("Blade.Runner.2049.2017.2160p.mkv", MovieGuess("Blade Runner 2049", 2017)),
        # Tags de release et groupes
        (
            "Night.of.the.Living.Dead.1968.REMASTERED.1080p.BluRay.x264-GROUP.mkv",
            MovieGuess("Night of the Living Dead", 1968),
        ),
        ("[YTS] Agent 327 (2017) [WEBRip] [1080p].mp4", MovieGuess("Agent 327", 2017)),
        ("The.General.1926.720p.WEB-DL.AAC2.0.H.264.mkv", MovieGuess("The General", 1926)),
        ("Nosferatu 1922 MULTI VOSTFR HEVC 10bit.mkv", MovieGuess("Nosferatu", 1922)),
        (
            "Le.Voyage.dans.la.Lune.1902.FRENCH.DVDRip.XviD.avi",
            MovieGuess("Le Voyage dans la Lune", 1902),
        ),
        ("Metropolis.1080p.BluRay.mkv", MovieGuess("Metropolis")),
        # Casse
        ("THE KID 1921.mkv", MovieGuess("The Kid", 1921)),
        (
            "le fabuleux destin d'amélie poulain (2001).mkv",
            MovieGuess("Le Fabuleux Destin d'Amélie Poulain", 2001),
        ),
        ("iCarly Movie (2010).mkv", MovieGuess("iCarly Movie", 2010)),
        # Dossier : seul le nom du fichier compte pour un film
        ("Sintel (2010)/Sintel.2010.mkv", MovieGuess("Sintel", 2010)),
        # Séries : SxxEyy
        ("Show.Name.S01E02.mkv", EpisodeGuess("Show Name", 1, 2)),
        ("show.name.s01e02.720p.hdtv.x264.mkv", EpisodeGuess("Show Name", 1, 2)),
        ("Show Name - S02E10 - The Title.mkv", EpisodeGuess("Show Name", 2, 10, "The Title")),
        ("Show.Name.S01E01E02.mkv", EpisodeGuess("Show Name", 1, 1)),
        ("Show.Name.S01E01-E02.1080p.mkv", EpisodeGuess("Show Name", 1, 1)),
        ("Show Name S1 E3.mkv", EpisodeGuess("Show Name", 1, 3)),
        ("Doctor.Who.2005.S03E07.mkv", EpisodeGuess("Doctor Who", 3, 7)),
        # Séries : 1x02
        ("show name 1x02.mp4", EpisodeGuess("Show Name", 1, 2)),
        ("Show Name - 3x12 - Finale.avi", EpisodeGuess("Show Name", 3, 12, "Finale")),
        # Séries : nom de la série dans les dossiers
        ("Show Name/Season 1/S01E02.mkv", EpisodeGuess("Show Name", 1, 2)),
        ("Show Name/Saison 02/S02E05 - Titre.mkv", EpisodeGuess("Show Name", 2, 5, "Titre")),
        ("Show Name (2019)/S01/s01e04.mkv", EpisodeGuess("Show Name", 1, 4)),
        # Séries : fichier numéroté dans un dossier de saison
        ("Show Name/Season 1/03.mkv", EpisodeGuess("Show Name", 1, 3)),
        ("Show Name/Saison 1/03 - Le Titre.mkv", EpisodeGuess("Show Name", 1, 3, "Le Titre")),
        ("Show Name/Season_2/Episode 5.mkv", EpisodeGuess("Show Name", 2, 5)),
        ("Show Name/S03/E07.mkv", EpisodeGuess("Show Name", 3, 7)),
        ("Season 1/03.mkv", EpisodeGuess("", 1, 3)),
    ],
)
def test_guess_video(path: str, expected: VideoGuess) -> None:
    assert guess_video(path) == expected


def test_numbered_file_outside_a_season_folder_is_a_movie() -> None:
    assert guess_video("Films/03.mkv") == MovieGuess("03")


def test_unparsable_name_falls_back_to_the_file_name() -> None:
    assert guess_video("1080p.mkv") == MovieGuess("1080p")
