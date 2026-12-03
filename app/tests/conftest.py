import os

# Pas d'écran en CI : Qt rend hors écran.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
