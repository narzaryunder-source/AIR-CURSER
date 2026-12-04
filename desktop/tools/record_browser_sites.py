"""Record a live Windows Dock click and three real Air Browser navigations in real time."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import traceback

from PySide6.QtCore import QObject, QPoint, Qt, QTimer
from PySide6.QtGui import QCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from aircursor_desktop import ui
from aircursor_desktop.settings import Settings


def main():
    if os.name != "nt" or not os.getenv("GITHUB_ACTIONS") or Path(ui.__file__).resolve().parents[1] != Path(sys.executable).parent:
        raise SystemExit("Requires a disposable Windows desktop with the real installed runtime.")
    target = Path("capture").resolve()
    target.mkdir(exist_ok=True)
    clip = target / "Air-Browser-Performance.mp4"
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise RuntimeError("Both FFmpeg and ffprobe are required.")
    events, requests, errors = [], [], []
    recorder = None
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        os.environ["AIRCURSOR_HOME"] = profile
        Settings().set(start_fullscreen=True, auto_switch=False, restore=False)
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
        app = QApplication([])
        def begin():
            nonlocal recorder
            desk = next(w for w in app.topLevelWidgets() if isinstance(w, ui.Desktop))
            assert desk.isVisible() and not desk.locked
            recorder = subprocess.Popen([ffmpeg, "-loglevel", "error", "-y", "-f", "gdigrab",
                "-draw_mouse", "1", "-framerate", "25", "-video_size", "1920x1080", "-i", "desktop",
                "-t", "29.2", "-an", "-c:v", "libx264", "-threads", "2", "-preset", "ultrafast",
                "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(clip)])
            start = time.perf_counter()
            def now():
                return round(time.perf_counter()-start,3)
            def later(seconds, fn):
                def invoke():
                    try:
                        fn()
                    except Exception:
                        errors.append(traceback.format_exc())
                        desk.close()
                QTimer.singleShot(max(1, round(1000*(seconds-now()))), invoke)
            def click():
                root = desk.view.rootObject()
                dock = root.findChild(QObject, "workspaceDock")
                size = root.property("dockSize")
                pos = dock.mapToScene(QPoint(11+size//2+size+5, round(dock.height()/2))).toPoint()
                QCursor.setPos(desk.view.mapToGlobal(pos))
                events.append([now(),"Dock click"])
                QTest.mouseClick(desk.view, Qt.MouseButton.LeftButton, pos=pos)
                assert "Air Browser" in desk.panels
                events.append([now(),"Browser window opened"])
                desk.panels["Air Browser"].showMaximized()
            def visit(url, new):
                browser = desk.panels["Air Browser"].content
                if new:
                    browser.add()
                browser.address.setFocus()
                browser.address.selectAll()
                QTest.keyClicks(browser.address, url)
                request = dict(url=url,start=now())
                requests.append(request)
                QTest.keyClick(browser.address, Qt.Key.Key_Return)
                view = browser.current()
                def loaded(ok):
                    if "finish" not in request:
                        request.update(finish=now(), reported_success=bool(ok), title=view.title(),
                                       final_url=view.url().toString())
                view.loadFinished.connect(loaded)
                def observe():
                    request.update(last_observed=now(), observed_title=view.title(),
                                   observed_url=view.url().toString())
                    view.page().runJavaScript("JSON.stringify({elements:document.querySelectorAll('*').length,images:document.images.length})",
                                              0, lambda data: request.update(document=json.loads(data)) if data else None)
                later(now()+5.5, observe)
            def scroll():
                browser = desk.panels["Air Browser"].content
                browser.current().page().runJavaScript("window.scrollBy({top:350,behavior:'smooth'})")
            later(1.5,click)
            later(2.4,lambda: visit("https://github.com/",False))
            later(12,lambda: visit("https://pixabay.com/",True))
            later(18.1,lambda: visit("https://en.wikipedia.org/wiki/Solar_System",True))
            later(25,scroll)
            later(27,scroll)
            later(30.5,desk.close)
        def safe_begin():
            try:
                begin()
            except Exception:
                errors.append(traceback.format_exc())
                app.quit()
        QTimer.singleShot(1500,safe_begin)
        result = ui.main()
        if recorder:
            if errors:
                recorder.terminate()
            recorder.wait(timeout=25)
        if errors:
            raise RuntimeError("\n".join(errors))
        assert result==0 and recorder.returncode==0 and len(requests)==3
        info=json.loads(subprocess.check_output([ffprobe,"-v","error","-show_streams","-show_format","-of","json",str(clip)]))
        stream=info["streams"][0]
        assert (stream["width"],stream["height"])==(1920,1080) and 28 <=float(info["format"]["duration"])<=30
        report=dict(duration_s=float(info["format"]["duration"]),frames=int(stream["nb_frames"]),
                    events=events,requests=requests)
        (target/"Air-Browser-Performance.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        print(json.dumps(report),flush=True)
if __name__=="__main__":
    main()
