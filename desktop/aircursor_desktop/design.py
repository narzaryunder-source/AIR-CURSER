"""Original AirCursor artwork and glass sampled in workspace coordinates."""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QImage, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtQuick import QQuickImageProvider
from .widgets import asset
from .artwork import scene_path

ICONS = {
    "Files": "files",
    "Air Browser": "browser",
    "Air Store": "store",
    "Air AI": "ai",
    "Launcher": "launcher",
    "Control Center": "control",
    "Settings": "settings",
    "Overview": "overview",
    "Terminal": "terminal",
    "Downloads": "downloads",
}


def icon(name):
    return QIcon(asset("icons/" + ICONS.get(name, "folder") + ".svg"))


class MaterialProvider(QQuickImageProvider):
    """Refract and tint the matching Gaussian-filtered wallpaper region inside a continuous rim."""

    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.sources = {}
        self.previews = {}

    def requestImage(self, key, size, requested):
        if key.startswith("preview/"):
            return self.previews.get(key.split("/")[1], QImage())
        scene, mode, *numbers = key.split("/")
        x, y, w, h, target_w, target_h, radius, strength = map(int, numbers)
        w, h = max(1, w), max(1, h)
        if scene not in self.sources:
            self.sources.clear()
            self.sources[scene] = QImage(scene_path(scene, True))
        src = self.sources[scene]
        if src.isNull():
            return QImage()
        zoom = max(target_w / src.width(), target_h / src.height())
        src_rect = QRectF(
            (src.width() - target_w / zoom) / 2 + x / zoom,
            (src.height() - target_h / zoom) / 2 + y / zoom,
            w / zoom,
            h / zoom,
        )
        img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        rect = QRectF(0.8, 0.8, w - 1.6, h - 1.6)
        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        p.setClipPath(path)
        # Sample the center once. Only the thin outer bands need displaced wallpaper.
        rim = min(6, w // 4, h // 4)
        displacement = (6 - rim) ** 2 / (8 * zoom)
        p.drawImage(rect, src, src_rect.adjusted(displacement, displacement, -displacement, -displacement))
        for inset in range(rim):
            band = QPainterPath()
            for steps in (inset, inset + 1):
                region = rect.adjusted(steps, steps, -steps, -steps)
                r = max(1, radius - steps)
                band.addRoundedRect(region, r, r)
            p.save()
            p.setClipPath(band, Qt.ClipOperation.IntersectClip)
            displacement = (6 - inset) ** 2 / (8 * zoom)
            p.drawImage(
                rect, src, src_rect.adjusted(displacement, displacement, -displacement, -displacement)
            )
            p.restore()
        dark = mode.startswith("dark")
        color = QColor("#152530" if dark else "#eef3f6")
        if mode.endswith("-tint"):
            color = QColor("#213c54" if dark else "#afd6ed")
        color.setAlpha(strength)
        p.fillPath(path, color)
        glow = QLinearGradient(0, 0, w, h)
        glow.setColorAt(0, QColor(255, 255, 255, 55))
        glow.setColorAt(0.44, QColor(255, 255, 255, 3))
        glow.setColorAt(1, QColor(235, 249, 255, 24))
        p.fillPath(path, QBrush(glow))
        p.setClipping(False)
        edge = QLinearGradient(0, 0, w / 3, h)
        edge.setColorAt(0, QColor(255, 255, 255, 205))
        edge.setColorAt(0.52, QColor(237, 249, 255, 62))
        edge.setColorAt(1, QColor(255, 255, 255, 124))
        p.setPen(QPen(QBrush(edge), 1.15))
        p.drawPath(path)
        p.end()
        size.setWidth(w)
        size.setHeight(h)
        return img
