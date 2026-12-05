"""A short, nonmodal observation of available resources when connecting the Windows desktop."""
from dataclasses import dataclass
from statistics import median
import time

import psutil
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QProgressBar, QVBoxLayout

from .widgets import asset, button


DURATION = 30


@dataclass(frozen=True)
class Sample:
    cpu: float
    free_gib: float
    total_gib: float
    low_battery: bool
    power: str


def sample_resources():
    cpu = psutil.cpu_percent(interval=0.2)
    memory = psutil.virtual_memory()
    try:
        battery = psutil.sensors_battery()
    except (NotImplementedError, OSError, psutil.Error):
        battery = None
    low_battery = bool(battery and battery.power_plugged is False and battery.percent <= 25)
    power = "Power status unavailable" if battery is None or battery.power_plugged is None else (
        "Plugged in" if battery.power_plugged else f"Battery {battery.percent:.0f}%"
    )
    return Sample(cpu, memory.available / 2**30, memory.total / 2**30, low_battery, power)


def recommendation(samples):
    if len(samples) < 3:
        return None
    memory = median(s.free_gib for s in samples) <= 1.5 or samples[-1].total_gib <= 4
    busy = median(s.cpu for s in samples) >= 75 or samples[-1].low_battery
    return memory, busy


class Adaptation(QDialog):
    def __init__(self, desk):
        super().__init__(desk, Qt.WindowType.Tool)
        self.desk = desk
        self.setWindowTitle("Adapting AirCursor")
        self.setMinimumWidth(360)
        self.samples = []
        self.pending = False
        self.started = time.monotonic()
        self.next_sample = self.started
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(12)
        header = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(QIcon(asset("aircursor.ico")).pixmap(40, 40))
        header.addWidget(logo)
        title = QLabel("Adapting AirCursor")
        title.setObjectName("heading")
        header.addWidget(title, 1)
        layout.addLayout(header)
        self.status = QLabel("Checking CPU load, available memory and power…")
        layout.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.setAccessibleName("Connection check progress")
        self.progress.setRange(0, DURATION * 10)
        self.progress.setValue(0)
        self.progress.setFormat("30 seconds remaining")
        layout.addWidget(self.progress)
        actions = QHBoxLayout()
        actions.addWidget(button("Return to Windows", desk.switch_to_windows))
        actions.addWidget(button("Use workspace now", self.hide))
        layout.addLayout(actions)
        self.timer = QTimer(self, interval=100)
        self.timer.timeout.connect(self.tick)

    def begin(self):
        self.show()
        self.raise_()
        self.timer.start()
        self.tick()

    def tick(self):
        now = time.monotonic()
        elapsed = now - self.started
        if elapsed >= DURATION:
            self.desk.finish_adaptation(self, recommendation(self.samples))
            return
        if self.isVisible():
            self.progress.setValue(int(elapsed * 10))
            remaining = DURATION - int(elapsed)
            self.progress.setFormat("1 second remaining" if remaining == 1 else f"{remaining} seconds remaining")
        if not self.pending and now >= self.next_sample:
            self.pending = True
            self.next_sample = now + 2
            self.desk.work.run(sample_resources, self.receive, lambda _: self.receive(None))

    def receive(self, sample):
        if self.desk.adaptation is not self:
            return
        self.pending = False
        if sample is not None:
            self.samples.append(sample)
            self.status.setText(f"CPU {sample.cpu:.0f}%   ·   {sample.free_gib:.1f} GiB available\n{sample.power}")
        else:
            self.status.setText("Resource reading unavailable. Retrying…")

    def stop(self):
        self.timer.stop()
        self.hide()
        self.deleteLater()
