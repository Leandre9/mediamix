"""Médiathèque de démonstration : noms reconnus et licences, sans accès réseau."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from mediacenter.library.recognition import EpisodeGuess, MovieGuess, guess_video

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "demo_library.py"


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("demo_library", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # requis par les dataclasses
    spec.loader.exec_module(module)
    return module


demo = load_script()

EXPECTED_FILMS = {
    "Big Buck Bunny": 2008,
    "Sintel": 2010,
    "Elephants Dream": None,
    "Tears of Steel": 2012,
    "Cosmos Laundromat - First Cycle": 2015,
    "Spring": 2019,
}


def test_film_names_are_recognized() -> None:
    guesses = {guess_video(m.path) for m in demo.FILMS}

    assert guesses == {MovieGuess(title, year) for title, year in EXPECTED_FILMS.items()}


def test_series_names_are_recognized() -> None:
    guesses = [guess_video(m.path) for m in demo.SERIES]

    assert guesses == [
        EpisodeGuess("Caminandes", 1, 1, "Llama Drama"),
        EpisodeGuess("Caminandes", 1, 2, "Gran Dillama"),
        EpisodeGuess("Caminandes", 1, 3, "Llamigos"),
    ]


def test_contents_meet_the_demo_requirements() -> None:
    assert len(demo.FILMS) >= 5
    assert len(demo.SERIES) >= 3
    assert len(demo.MUSIC) >= 20
    paths = [demo.destination(Path("demo"), m) for m in demo.MEDIA]
    assert len(set(paths)) == len(paths)


@pytest.mark.parametrize("media", demo.MEDIA, ids=lambda m: m.path)
def test_every_media_has_a_free_license(media: Any) -> None:
    text = demo.license_text(media)

    assert media.license[0] in {"CC BY 2.5", "CC BY 3.0", "CC BY-SA 3.0", "CC BY-ND 3.0",
                                "CC BY 4.0", "CC0 1.0", "Domaine public"}  # fmt: skip
    assert media.url.startswith("https://")
    assert media.author in text and media.license[1] in text


def test_dry_run_downloads_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert demo.main(["--dest", str(tmp_path), "--dry-run"]) == 0

    assert list(tmp_path.iterdir()) == []
    assert "médias, environ" in capsys.readouterr().out
