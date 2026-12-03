"""Bounded local artwork import. Only decoded raster pixels enter the workspace."""
from hashlib import sha256
from pathlib import Path
import re

from PySide6.QtCore import QIODevice, QSaveFile, Qt
from PySide6.QtGui import QImageReader

from .settings import data_dir
from .widgets import asset

SCENES = ("shore", "fjord", "violet", "copper")


def personal(token):
    return isinstance(token, str) and bool(re.fullmatch(r"local-[0-9a-f]{32}", token))


def art_folder():
    return Path(data_dir()) / "Artwork"


def scene_path(scene, blur=False):
    tail = "-blur.jpg" if blur else ".jpg"
    if personal(scene):
        return str(art_folder() / (scene + tail))
    return asset((scene if scene in SCENES else "shore") + tail)


def save_pixels(image, path, fmt):
    out = QSaveFile(str(path))
    if not out.open(QIODevice.OpenModeFlag.WriteOnly) or not image.save(out, fmt, 93) or not out.commit():
        raise OSError("Windows could not save the selected artwork.")


def import_picture(path, *, icon=False):
    path = Path(path)
    if path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("Choose an image smaller than 64 MiB.")
    reader = QImageReader(str(path))
    if bytes(reader.format()).lower() not in (b"png", b"jpeg", b"webp", b"ico", b"bmp"):
        raise ValueError("Choose a PNG, JPEG, WebP, BMP or ICO image.")
    size = reader.size()
    if not size.isValid() or size.width() * size.height() > 45_000_000:
        raise ValueError("Choose an image with at most 45 megapixels.")
    edge = 256 if icon else 3840
    if max(size.width(), size.height()) > edge:
        reader.setScaledSize(size.scaled(edge, edge, Qt.AspectRatioMode.KeepAspectRatio))
    reader.setAutoTransform(True)
    image = reader.read()
    if image.isNull():
        raise ValueError("Windows could not decode the selected image.")
    digest = sha256(f"{image.width()}x{image.height()}:{image.format().value}".encode())
    digest.update(image.constBits())
    token = "local-" + digest.hexdigest()[:32]
    folder = art_folder()
    folder.mkdir(exist_ok=True)
    if icon:
        save_pixels(image, folder / (token + ".png"), "PNG")
    else:
        blur = image.scaledToWidth(min(56, image.width()), Qt.TransformationMode.SmoothTransformation)
        save_pixels(blur, scene_path(token, True), "JPG")
        save_pixels(image, scene_path(token), "JPG")
    return token
