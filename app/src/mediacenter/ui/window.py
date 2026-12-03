"""Fenêtre principale de l'interface de salon."""

from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QWindow
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow

MAIN_QML = Path(__file__).parent / "qml" / "main.qml"


class MainWindow:
    """Charge main.qml et garde une référence vers la fenêtre."""

    def __init__(self) -> None:
        self.engine = QQmlApplicationEngine()
        self.engine.load(QUrl.fromLocalFile(str(MAIN_QML)))
        roots = self.engine.rootObjects()
        if not roots or not isinstance(roots[0], QQuickWindow):
            raise RuntimeError(f"Impossible de charger la fenêtre QML : {MAIN_QML}")
        self.window: QQuickWindow = roots[0]

    def show(self) -> None:
        """Affiche la fenêtre en plein écran."""
        self.window.setVisibility(QWindow.Visibility.FullScreen)
