"""Run an actual Python project build and a short video edit with the installed workspace active."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time


def main():
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    from aircursor_desktop import media, ui
    from aircursor_desktop.settings import Settings

    runtime = Path(sys.executable).parent
    if os.name != "nt" or Path(ui.__file__).resolve().parents[1] != runtime:
        raise RuntimeError("Run with the installed Windows runtime.")
    dist = Path("desktop/dist").resolve()
    clip = dist / "Air-macOS-Demo.mp4"
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not clip.is_file() or not ffmpeg or not ffprobe:
        raise RuntimeError("The recorded Windows demonstration and FFmpeg are required.")

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        folder = Path(temp)
        os.environ["AIRCURSOR_HOME"] = str(folder / "profile")
        Settings().set(low_memory=True, restore=False, auto_switch=False)
        result, errors = {}, []

        def exercise():
            try:
                package = runtime / "aircursor_desktop"
                project = folder / "project"
                shutil.copytree(package, project, ignore=shutil.ignore_patterns("__pycache__"))
                count = len(list(project.rglob("*.py")))
                start = time.perf_counter()
                subprocess.run([sys.executable, "-m", "compileall", "-q", "-f", str(project)],
                               check=True, timeout=90)
                result["python_build_seconds"] = round(time.perf_counter() - start, 3)
                assert len(list(project.rglob("*.pyc"))) == count and count > 10
                result["python_modules_compiled"] = count

                target = folder / "excerpt.mp4"
                start = time.perf_counter()
                with media.new_export(target) as out:
                    subprocess.run([ffmpeg, *media.trim_args(clip, 17, 23, out)], check=True, timeout=90)
                result["video_export_seconds"] = round(time.perf_counter() - start, 3)
                probe = subprocess.check_output([ffprobe, "-v", "error", "-show_format", "-show_streams",
                                                "-of", "json", str(target)], text=True, timeout=20)
                info = json.loads(probe)
                video = next(s for s in info["streams"] if s["codec_type"] == "video")
                duration = float(info["format"]["duration"])
                assert video["codec_name"] == "h264" and (video["width"], video["height"]) == (1920, 1080)
                assert 5.8 <= duration <= 6.2
                result["exported_clip_seconds"] = duration
                result["exported_size"] = [video["width"], video["height"]]
            except Exception as exc:
                errors.append(exc)

        app = QApplication([])
        desk = ui.Desktop()
        app.applicationStateChanged.connect(desk.application_state)
        desk.start()
        gui_ticks = []
        timer = QTimer(desk, interval=50)
        timer.timeout.connect(lambda: gui_ticks.append(time.perf_counter()))
        worker = threading.Thread(target=exercise, daemon=True)
        timer.start()
        worker.start()
        # Keep normal Qt events (and the task progress timer) running during both workloads.
        poll = QTimer(desk, interval=100)
        poll.timeout.connect(lambda: None if worker.is_alive() else app.quit())
        poll.start()
        app.exec()
        worker.join()
        desk.close()
        if errors:
            raise errors[0]
        assert len(gui_ticks) >= 2
        result["qt_timer_ticks"] = len(gui_ticks)
        result["largest_50ms_timer_gap_ms"] = round(1000 * max(b-a for a, b in zip(gui_ticks, gui_ticks[1:])), 1)
        (dist / "creator-workloads.json").write_text(json.dumps(result, indent=2))
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
