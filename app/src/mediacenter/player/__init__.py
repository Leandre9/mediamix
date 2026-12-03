"""Lecture : pilotage de libmpv (lecture, pause, seek, sous-titres)."""

from mediacenter.player.base import PlaybackState, Player
from mediacenter.player.fake import FakePlayer
from mediacenter.player.mpv_player import MpvPlayer

__all__ = ["FakePlayer", "MpvPlayer", "PlaybackState", "Player"]
