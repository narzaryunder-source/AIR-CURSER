"""Encode real Qt window captures using the measured time between frames (CI host only)."""
import json
from pathlib import Path

from PIL import Image, ImageOps


def main():
    source = Path("connection-frames")
    times = json.loads((source / "timing.json").read_text())
    ticks = [round(t * 100) for t in times]  # GIF time base is 1/100 second.
    delays = [(b - a) * 10 for a, b in zip(ticks, ticks[1:])]
    if len(delays) < 30 or min(delays) <= 0:
        raise ValueError("Incomplete capture or invalid timestamps")
    frames = []
    for i in range(1, len(delays) + 1):
        with Image.open(source / f"{i:04}.png") as frame:
            frames.append(frame.convert("RGB"))
    size = max(f.width for f in frames), max(f.height for f in frames)
    images = [ImageOps.pad(f, size, color=f.getpixel((0, 0))) if f.size != size else f for f in frames]
    target = Path("connection-evidence/AirCursor-connection.gif")
    images[0].save(target, save_all=True, append_images=images[1:], duration=delays, loop=0)
    with Image.open(target) as preview:
        total = 0
        for i in range(preview.n_frames):
            preview.seek(i)
            total += preview.info["duration"]
        if preview.n_frames < 30 or total != sum(delays):
            raise ValueError("Encoded preview failed timing or motion checks")
        print(f"Verified {preview.n_frames} frames over {total / 1000:.2f} seconds")


if __name__ == "__main__":
    main()
