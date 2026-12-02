"""Record the native desktop at wall-clock speed, burn measured captions and validate the MP4."""
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time


def timestamp(seconds):
    ms = round(seconds * 1000)
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"


def main():
    if os.name != "nt" or os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("AIRCURSOR_APPROVE_LIFECYCLE") != "1":
        raise SystemExit("Requires approved Windows Actions runner.")
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    root = Path(os.environ["LOCALAPPDATA"]) / "Programs/AirCursor/runtime"
    worker = Path(__file__).with_name("demo_session.py").resolve()
    target = Path("desktop/dist").resolve()
    target.mkdir(exist_ok=True)
    game = Path(os.environ["AIRCURSOR_GAME_DIR"]).resolve()
    if not (game / "LICENSE.txt").is_file():
        raise RuntimeError("The upstream game checkout is missing.")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp, ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(SimpleHTTPRequestHandler, directory=str(game))
    ) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        folder = Path(temp)
        events = folder / "events.json"
        raw = folder / "desktop.mkv"
        env = dict(os.environ, AIRCURSOR_HOME=str(folder/"profile"), AIRCURSOR_DEMO_EVENTS=str(events),
                   AIRCURSOR_DEMO_GAME=f"http://127.0.0.1:{server.server_port}/")
        origin = time.perf_counter()
        env["AIRCURSOR_DEMO_EPOCH"] = str(origin)
        recorder = subprocess.Popen([
            ffmpeg, "-hide_banner", "-loglevel", "warning", "-nostats", "-y", "-f", "gdigrab",
            "-draw_mouse", "1", "-framerate", "25", "-video_size", "1920x1080", "-i", "desktop",
            "-an", "-c:v", "libx264", "-threads", "2", "-preset", "ultrafast", "-crf", "20",
            "-pix_fmt", "yuv420p", str(raw)
        ], stdin=subprocess.PIPE)
        try:
            time.sleep(2)
            if recorder.poll() is not None:
                raise RuntimeError("FFmpeg could not record the Windows desktop.")
            subprocess.run([str(root/"python.exe"), str(worker)], env=env, check=True, timeout=167)
        finally:
            if recorder.poll() is None:
                recorder.communicate(input=b"q\n", timeout=25)
            server.shutdown()
        if recorder.returncode:
            raise RuntimeError(f"Windows screen recorder exited with {recorder.returncode}")
        duration = float(subprocess.check_output([ffprobe, "-v", "error", "-show_entries", "format=duration",
            "-of", "default=nw=1:nk=1", str(raw)], text=True))
        if not 120 <= duration <= 180:
            raise ValueError(f"Unexpected live recording duration: {duration:.2f} seconds.")
        captions = [[0.4, "AirCursor for Windows | Live desktop capture on a GitHub-hosted runner."]]
        captions.extend(json.loads(events.read_text(encoding="utf-8")))
        with (folder/"demo.srt").open("w", encoding="utf-8") as subtitles:
            for i, (start, message) in enumerate(captions):
                end = captions[i+1][0] if i+1 < len(captions) else duration
                if start < end:
                    subtitles.write(f"{i+1}\n{timestamp(start)} --> {timestamp(end)}\n{message}\n\n")
        final = target/"Air-macOS-Demo.mp4"
        style = "FontName=Segoe UI,FontSize=14,Alignment=8,MarginV=13,BorderStyle=3,Outline=1,Shadow=0,BackColour=&H58251B13"
        subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "warning", "-y", "-i", str(raw),
            "-vf", f"subtitles=demo.srt:force_style='{style}'", "-c:v", "libx264", "-threads", "3",
            "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(final)], cwd=folder, check=True)
        probe = json.loads(subprocess.check_output([ffprobe, "-v", "error", "-show_format", "-show_streams",
            "-of", "json", str(final)], text=True))
        stream = probe["streams"][0]
        assert (stream["width"], stream["height"], stream["codec_name"]) == (1920, 1080, "h264")
        assert abs(duration - float(probe["format"]["duration"])) < 0.2
        report = dict(duration_seconds=duration, width=1920, height=1080, frame_rate=stream["avg_frame_rate"],
                      frames=int(stream["nb_frames"]), events=captions, game_revision=os.getenv("AIRCURSOR_GAME_REV"))
        (target/"demo-verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
