import os

from PySide6.QtQuick import QQuickWindow, QSGRendererInterface

# Pas d'écran en CI : Qt rend hors écran.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# Rendu sur le thread principal : grabWindow() attend le thread de rendu, qui a besoin du GIL
# pour exécuter le rendu libmpv écrit en Python ; avec la boucle « threaded », les deux
# s'attendent mutuellement.
os.environ.setdefault("QSG_RENDER_LOOP", "basic")

# Même moteur graphique que l'application (voir app.py), requis par le rendu libmpv.
QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.OpenGL)
