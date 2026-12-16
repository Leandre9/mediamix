"""Détection des fichiers .srt voisins d'une vidéo."""

from pathlib import Path

from mediacenter.player import find_external_subtitles
from mediacenter.player.subtitles import subtitle_language


def touch(folder: Path, *names: str) -> None:
    for name in names:
        (folder / name).write_text("1\n00:00:01,000 --> 00:00:02,000\nBonjour\n")


def test_finds_exact_name_first_then_language_variants(tmp_path: Path) -> None:
    touch(tmp_path, "Film.mkv", "Film.fr.srt", "Film.srt", "Film.en.forced.srt")

    found = find_external_subtitles(str(tmp_path / "Film.mkv"))

    assert found == [
        str(tmp_path / "Film.srt"),
        str(tmp_path / "Film.en.forced.srt"),
        str(tmp_path / "Film.fr.srt"),
    ]


def test_ignores_other_videos_and_formats(tmp_path: Path) -> None:
    touch(tmp_path, "Film.mkv", "Film2.srt", "Autre.srt", "Film.ass", "Film.srt.txt")
    (tmp_path / "Film.dir.srt").mkdir()

    assert find_external_subtitles(str(tmp_path / "Film.mkv")) == []


def test_extension_and_name_are_case_insensitive(tmp_path: Path) -> None:
    touch(tmp_path, "film.mp4", "FILM.FR.SRT")

    assert find_external_subtitles(str(tmp_path / "film.mp4")) == [str(tmp_path / "FILM.FR.SRT")]


def test_accepts_file_urls(tmp_path: Path) -> None:
    folder = tmp_path / "Mes films"
    folder.mkdir()
    touch(folder, "Sintel.webm", "Sintel.srt")

    found = find_external_subtitles((folder / "Sintel.webm").as_uri())

    assert found == [str(folder / "Sintel.srt")]


def test_remote_media_and_missing_folders_give_nothing(tmp_path: Path) -> None:
    assert find_external_subtitles("smb://nas/films/Film.mkv") == []
    assert find_external_subtitles("https://example.org/Film.mkv") == []
    assert find_external_subtitles(str(tmp_path / "absent" / "Film.mkv")) == []


def test_language_is_read_from_the_file_name() -> None:
    assert subtitle_language("/f/Film.fr.srt", "/f/Film.mkv") == "fr"
    assert subtitle_language("/f/FILM.ENG.forced.srt", "file:///f/Film.mkv") == "eng"
    assert subtitle_language("/f/Film.srt", "/f/Film.mkv") is None
    assert subtitle_language("/f/Film.director.srt", "/f/Film.mkv") is None
