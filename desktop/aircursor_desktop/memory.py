"""Choose the smaller workspace at launch on Windows PCs with limited memory."""

import sys

import psutil


def low_memory(settings):
    choice = settings.get("low_memory")
    if isinstance(choice, bool):
        return choice
    if sys.platform != "win32":
        return False
    ram = psutil.virtual_memory()
    return ram.total <= 4 * 1024**3 or ram.available <= 1536 * 1024**2
