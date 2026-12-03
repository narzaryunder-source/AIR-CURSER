"""Resolve Windows shell icons on Qt Quick's image loader thread."""
from functools import lru_cache
import os

from PySide6.QtCore import QFileInfo
from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtWidgets import QFileIconProvider

from .widgets import asset


@lru_cache(maxsize=64)
def read_icon(path):
    # A shell extension or a removable drive can take time to return its icon.
    if os.path.isabs(path) and not path.startswith(("//", "\\\\")):
        image = QFileIconProvider().icon(QFileInfo(path)).pixmap(80, 80).toImage()
        if not image.isNull():
            return image
    return QImage(asset("icons/overview.svg"))


class ShellIcons(QQuickImageProvider):
    def __init__(self):
        super().__init__(self.ImageType.Image, self.Flag.ForceAsynchronousImageLoading)

    def requestImage(self, key, size, requested):
        try:
            path = os.fsdecode(bytes.fromhex(key))
        except ValueError:
            return QImage()
        return read_icon(path)
