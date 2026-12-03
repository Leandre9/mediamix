from pytestqt.qtbot import QtBot

from mediacenter.ui import MainWindow


def test_main_window_opens(qtbot: QtBot) -> None:
    window = MainWindow()
    window.show()
    qtbot.waitExposed(window.window)
    assert window.window.isVisible()
