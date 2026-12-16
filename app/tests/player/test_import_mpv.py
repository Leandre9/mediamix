"""Chargement de libmpv depuis un chemin explicite (AppImage)."""

import ctypes.util
import sys
from pathlib import Path

import pytest

from mediacenter.player.mpv_player import LIBMPV_ENV, import_mpv

# Faux module ``mpv`` : note ce que renvoie la recherche de libmpv au moment de l'import.
FAKE_MPV = "import ctypes.util\nfound = ctypes.util.find_library('mpv')\n"


@pytest.fixture
def fake_mpv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "mpv.py").write_text(FAKE_MPV)
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.delitem(sys.modules, "mpv", raising=False)


@pytest.mark.usefixtures("fake_mpv")
def test_libmpv_path_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(LIBMPV_ENV, "/opt/MediaMix/usr/lib/libmpv.so.2")
    original = ctypes.util.find_library

    module = import_mpv()

    assert module.found == "/opt/MediaMix/usr/lib/libmpv.so.2"
    # La recherche des bibliothèques n'est détournée que pendant l'import.
    assert ctypes.util.find_library is original


@pytest.mark.usefixtures("fake_mpv")
def test_system_libmpv_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(LIBMPV_ENV, raising=False)
    monkeypatch.setattr(ctypes.util, "find_library", lambda name: f"system-{name}")

    assert import_mpv().found == "system-mpv"
