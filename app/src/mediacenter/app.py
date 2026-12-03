"""Point d'entrée de MediaMix : application Qt avec boucle asyncio intégrée (qasync)."""

import asyncio
import sys

from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickWindow, QSGRendererInterface
from qasync import QEventLoop

from mediacenter.ui import MainWindow


def main() -> None:
    """Lance la fenêtre QML plein écran et fait tourner asyncio dans la boucle Qt."""
    QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.OpenGL)
    app = QGuiApplication(sys.argv)

    loop = QEventLoop(app)
    asyncio.set_event_loop(loop)

    quit_event = asyncio.Event()
    app.aboutToQuit.connect(quit_event.set)

    window = MainWindow()
    window.show()

    with loop:
        loop.run_until_complete(quit_event.wait())
