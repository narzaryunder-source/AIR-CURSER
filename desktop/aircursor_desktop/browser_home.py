"""Local new-tab UI stays usable offline and starts Chromium only on first navigation."""

from functools import lru_cache

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QColor, QImageReader, QPainter, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget
from .design import icon
from .artwork import scene_path
from .widgets import asset, button, label


@lru_cache(maxsize=1)
def wallpaper(scene):
    reader = QImageReader(scene_path(scene))
    if not reader.canRead():
        reader = QImageReader(scene_path("shore"))
    reader.setScaledSize(reader.size().scaled(QSize(1280, 720), Qt.AspectRatioMode.KeepAspectRatio))
    return QPixmap.fromImage(reader.read())


@lru_cache(maxsize=1)
def scaled_wallpaper(scene, width, height):
    return wallpaper(scene).scaled(
        QSize(width, height),
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )


class NewTab(QWidget):
    navigate = Signal(str)

    def __init__(self, private, bookmarks, scene="shore"):
        super().__init__()
        self.private = private
        self.scene = scene
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 18, 30, 24)
        layout.addStretch(3)
        group = QFrame()
        group.setObjectName("startPageCard")
        group.setMaximumWidth(550)
        group.setStyleSheet("QFrame#startPageCard {background:rgba(14,32,49,196);"
                            "border:1px solid rgba(215,235,247,112);border-radius:22px}")
        box = QVBoxLayout(group)
        box.setContentsMargins(26, 22, 26, 23)
        box.setSpacing(12)
        mark = QLabel()
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setPixmap(icon("Air Browser").pixmap(54, 54))
        box.addWidget(mark)
        heading = label("Private browsing" if private else "Air Browser")
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        heading.setStyleSheet("color:white;font-size:32px;font-weight:600;letter-spacing:-1px")
        box.addWidget(heading)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search or enter a web address")
        self.search.setMinimumWidth(340)
        self.search.setFixedHeight(43)
        self.search.setStyleSheet(
            "background:rgba(247,251,253,238);color:#223640;border:1px solid white;border-radius:15px;padding:0 17px"
        )
        self.search.returnPressed.connect(lambda: self.navigate.emit(self.search.text()))
        box.addWidget(self.search)
        caption = label("Favorites" if not private else "Quick links")
        caption.setStyleSheet("color:#d9e9f1;font-weight:600;font-size:12px")
        box.addWidget(caption)
        links = QHBoxLayout()
        links.setSpacing(8)
        urls = bookmarks[:3] if not private else []
        if not urls:
            urls = ["https://www.wikipedia.org/", "https://duckduckgo.com/", "https://github.com/"]
        from urllib.parse import urlsplit

        for url in urls:
            host = urlsplit(url).hostname or url
            link = button(host.removeprefix("www."), lambda u=url: self.navigate.emit(u))
            mark_name = {"github.com": "github", "duckduckgo.com": "duckduckgo"}.get(host)
            if mark_name:
                link.setIcon(QIcon(asset(f"app-logos/{mark_name}.png")))
            link.setMinimumHeight(37)
            link.setStyleSheet(
                "QPushButton {background:rgba(61,91,112,188);color:white;"
                "border:1px solid rgba(230,246,255,88);border-radius:9px;padding:5px 10px}"
                "QPushButton:hover {background:#4b708c}"
            )
            links.addWidget(link)
        box.addLayout(links)
        layout.addWidget(group, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(3)

    def paintEvent(self, event):
        p = QPainter(self)
        background = scaled_wallpaper(self.scene, self.width(), self.height())
        p.drawPixmap(
            (self.width() - background.width()) // 2,
            (self.height() - background.height()) // 2,
            background,
        )
        p.fillRect(self.rect(), QColor(15, 28, 49, 115 if self.private else 47))
