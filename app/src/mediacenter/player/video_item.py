"""Élément QML qui affiche la vidéo de ``MpvPlayer`` grâce à l'API de rendu OpenGL de libmpv.

Utilisation en QML (le graphisme de la fenêtre doit être OpenGL, voir ``app.py``)::

    import MediaMix.Player

    MpvVideoItem { objectName: "video"; anchors.fill: parent }

puis côté Python : ``item.set_player(player)``. Les éléments QML déclarés après lui
s'affichent par-dessus la vidéo (barre de lecture, menus).
"""

from typing import Any

from PySide6.QtCore import QSize, Qt, Signal, Slot
from PySide6.QtGui import QOpenGLContext
from PySide6.QtOpenGL import QOpenGLFramebufferObject
from PySide6.QtQml import QmlElement
from PySide6.QtQuick import QQuickFramebufferObject

from mediacenter.player.mpv_player import MpvPlayer

QML_IMPORT_NAME = "MediaMix.Player"
QML_IMPORT_MAJOR_VERSION = 1


def _get_proc_address(_ctx: Any, name: bytes) -> int:
    """Résout une fonction OpenGL pour libmpv, dans le contexte OpenGL courant de Qt."""
    context = QOpenGLContext.currentContext()
    if context is None:
        return 0
    return int(context.getProcAddress(name))


class _MpvRenderer(QQuickFramebufferObject.Renderer):
    """Dessine l'image courante de libmpv dans le FBO de l'élément (thread de rendu)."""

    def __init__(self, item: "MpvVideoItem") -> None:
        super().__init__()
        self._item = item
        self._context: Any = None
        self._proc_address_fn: Any = None
        self._fbo: QOpenGLFramebufferObject | None = None

    def createFramebufferObject(self, size: QSize) -> QOpenGLFramebufferObject:  # noqa: N802
        # Référence gardée : Qt utilise ce FBO, mais n'en prend pas la propriété côté Python.
        self._fbo = QOpenGLFramebufferObject(size)
        return self._fbo

    def render(self) -> None:
        player = self._item.player
        if player is None:
            return
        if self._context is None:
            self._context = self._create_context(player)
        fbo = self.framebufferObject()
        self._context.render(
            flip_y=False,
            opengl_fbo={"w": fbo.width(), "h": fbo.height(), "fbo": fbo.handle()},
            # Ne pas bloquer le thread de rendu de Qt en attendant l'heure d'affichage de
            # l'image : Qt gère déjà la synchronisation (et grabWindow resterait bloqué).
            block_for_target_time=False,
        )

    def _create_context(self, player: MpvPlayer) -> Any:
        import mpv  # import tardif, comme dans mpv_player

        # Garder une référence au callback ctypes : libmpv l'appelle tant que le contexte vit.
        self._proc_address_fn = mpv.MpvGlGetProcAddressFn(_get_proc_address)
        context = mpv.MpvRenderContext(
            player.mpv,
            "opengl",
            opengl_init_params={"get_proc_address": self._proc_address_fn},
        )
        # Appelé par libmpv quand une image est prête : on redemande un rendu à Qt.
        context.update_cb = self._item.frame_ready.emit
        self._item.render_context_created.emit()
        # Libère le contexte quand la scène est détruite (fermeture de la fenêtre), sur le
        # thread de rendu, contexte OpenGL actif : libmpv l'exige avant sa propre fermeture.
        window = self._item.window()
        if window is not None:
            window.sceneGraphInvalidated.connect(
                self.free_context, Qt.ConnectionType.DirectConnection
            )
        return context

    def free_context(self) -> None:
        """Libère le contexte de rendu libmpv (sans effet s'il n'existe pas)."""
        if self._context is not None:
            self._context.update_cb = None
            self._context.free()
            self._context = None


@QmlElement
class MpvVideoItem(QQuickFramebufferObject):
    """Surface vidéo à placer dans la scène QML."""

    frame_ready = Signal()
    """Émis depuis le thread de libmpv ; relayé en file d'attente vers ``update()``."""
    render_context_created = Signal()
    """Émis depuis le thread de rendu ; relayé en file d'attente vers le lecteur."""

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self._player: MpvPlayer | None = None
        # Référence Python gardée : sans elle, PySide peut détruire le renderer utilisé par Qt.
        self._renderer: _MpvRenderer | None = None
        # Le FBO de Qt a son origine en bas à gauche, celui de libmpv en haut.
        self.setMirrorVertically(True)
        self.frame_ready.connect(self._request_update, Qt.ConnectionType.QueuedConnection)

    @property
    def player(self) -> MpvPlayer | None:
        return self._player

    def set_player(self, player: MpvPlayer) -> None:
        """Associe le lecteur dont l'image est affichée.

        La lecture demandée avant le premier rendu démarre dès que le contexte est prêt.
        """
        self._player = player
        player.wait_for_video_output()
        self.render_context_created.connect(
            player.video_output_ready, Qt.ConnectionType.QueuedConnection
        )
        self.update()

    def createRenderer(self) -> QQuickFramebufferObject.Renderer:  # noqa: N802
        self._renderer = _MpvRenderer(self)
        return self._renderer

    @Slot()
    def _request_update(self) -> None:
        self.update()
