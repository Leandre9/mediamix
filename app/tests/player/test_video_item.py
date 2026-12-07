"""Test d'intégration : vraie libmpv, rendu dans une scène QML.

Il demande libmpv, ffmpeg (pour générer une vidéo de test) et un contexte OpenGL
(par exemple ``QT_QPA_PLATFORM=xcb xvfb-run -a uv run pytest``). Sinon, il est ignoré.
"""

import gc
import shutil
import subprocess
from pathlib import Path

import pytest
from PySide6.QtCore import QByteArray, QUrl
from PySide6.QtGui import QOffscreenSurface, QOpenGLContext
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from pytestqt.qtbot import QtBot

from mediacenter.player import MpvPlayer, PlaybackState

QML = """
import QtQuick
import QtQuick.Window
import MediaMix.Player

Window {
    width: 320
    height: 180
    visible: true
    color: "black"

    MpvVideoItem { objectName: "video"; anchors.fill: parent }

    // Un élément QML au-dessus de la vidéo, comme la future barre de lecture.
    Rectangle { objectName: "overlay"; width: 40; height: 40; color: "#ff00ff" }
}
"""


def _opengl_available() -> bool:
    context = QOpenGLContext()
    if not context.create():
        return False
    surface = QOffscreenSurface()
    surface.create()
    return context.makeCurrent(surface)


@pytest.fixture
def sample_video(tmp_path: Path) -> Path:
    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg absent")
    # Moitié haute rouge, moitié basse bleue : permet de vérifier le sens de l'image.
    path = tmp_path / "red-over-blue.webm"
    colors = "color=red:size=320x90:duration=2[top];color=blue:size=320x90:duration=2[bottom]"
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-filter_complex", f"{colors};[top][bottom]vstack"]
        + ["-c:v", "libvpx-vp9", "-deadline", "realtime", str(path)],
        check=True,
    )
    return path


def test_video_is_rendered_under_qml_overlay(qtbot: QtBot, sample_video: Path) -> None:
    try:
        import mpv  # noqa: F401
    except (ImportError, OSError):
        pytest.skip("libmpv absente")
    if not _opengl_available():
        pytest.skip("pas de contexte OpenGL")

    import mediacenter.player.video_item  # noqa: F401  (enregistre MpvVideoItem en QML)

    engine = QQmlApplicationEngine()
    engine.loadData(QByteArray(QML.encode()), QUrl("inline.qml"))
    window = engine.rootObjects()[0]
    assert isinstance(window, QQuickWindow)
    item = window.findChild(mediacenter.player.video_item.MpvVideoItem, "video")
    assert item is not None

    player = MpvPlayer()
    item.set_player(player)
    try:
        qtbot.waitExposed(window)
        player.play(str(sample_video))
        qtbot.waitUntil(lambda: (player.position or 0.0) > 0.5, timeout=10_000)

        image = window.grabWindow()
        top_pixel = image.pixelColor(200, 40)
        bottom_pixel = image.pixelColor(200, 140)
        overlay_pixel = image.pixelColor(10, 10)
        # Vidéo affichée, et dans le bon sens.
        assert top_pixel.red() > 200 and top_pixel.blue() < 60
        assert bottom_pixel.blue() > 200 and bottom_pixel.red() < 60
        assert (overlay_pixel.red(), overlay_pixel.green(), overlay_pixel.blue()) == (255, 0, 255)

        with qtbot.waitSignal(player.playback_finished, timeout=10_000):
            pass
        assert player.state is PlaybackState.STOPPED
    finally:
        # Ordre imposé par libmpv : détruire la scène (libère le contexte de rendu), puis mpv.
        window.close()
        del window, item
        del engine
        gc.collect()
        player.shutdown()
