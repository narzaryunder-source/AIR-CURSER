"""Exercise the real Ubuntu Audacity binary in an isolated graphical test session."""
from datetime import datetime
import math
import os
from pathlib import Path
import select
import struct
import subprocess
import sys
import time
import wave

home = Path.home()
config = home / ".config/audacity"
config.mkdir(parents=True, exist_ok=True)
# Enable the upstream scripting module only for this temporary test user.
module = next(Path("/usr/lib").rglob("mod-script-pipe.so"))
os.environ["AUDACITY_MODULES_PATH"] = str(module.parent)
timestamp = datetime.fromtimestamp(module.stat().st_mtime).isoformat(timespec="seconds")
(config / "audacity.cfg").write_text(f"""[ModulePath]
mod-script-pipe={module}
[ModuleDateTime]
mod-script-pipe={timestamp}
[Module]
mod-script-pipe=1
[GUI]
ShowSplashScreen=0
[Update]
DefaultUpdatesChecking=0
""")
studio = home / "Music/AirCursor Studio"
studio.mkdir(parents=True, exist_ok=True)
source, project, output = [studio / name for name in ("phone take.wav", "session.aup3", "mix.wav")]
with wave.open(str(source), "wb") as w:
    w.setparams((1, 2, 44100, 0, "NONE", ""))
    w.writeframes(b"".join(struct.pack("<h", int(12000 * math.sin(i * math.tau * 330 / 44100))) for i in range(44100)))

proc = subprocess.Popen(["bash", sys.argv[1]], cwd=home)
uid = os.getuid()
send = Path(f"/tmp/audacity_script_pipe.to.{uid}")
receive = Path(f"/tmp/audacity_script_pipe.from.{uid}")
try:
    # Debian's first-run welcome dialog blocks initialization of modules until
    # dismissed. CI uses a fresh HOME, so dismiss only this known first-run UI.
    welcome_deadline = time.monotonic() + 35
    while time.monotonic() < welcome_deadline and proc.poll() is None:
        found = subprocess.run(
            ["xdotool", "search", "--onlyvisible", "--name", "Welcome to Audacity"],
            capture_output=True, text=True, check=False,
        )
        if found.returncode == 0 and found.stdout.strip():
            window = found.stdout.splitlines()[0]
            # Xvfb runs without a window manager, so EWMH activation alone may
            # not focus the popup; raise and focus it directly as well.
            subprocess.run(["xdotool", "windowraise", window], check=False)
            subprocess.run(["xdotool", "windowfocus", "--sync", window], check=False)
            # Navigate the dialog's accessible controls. A fresh Audacity
            # profile's “Get Started” action is a focusable control, but is not
            # its default button; a blind Return or close would exit Audacity.
            for _ in range(12):
                subprocess.run(["xdotool", "key", "--clearmodifiers", "Tab", "Return"], check=False)
                still_open = subprocess.run(
                    ["xdotool", "search", "--onlyvisible", "--name", "Welcome to Audacity"],
                    capture_output=True, text=True, check=False,
                )
                if still_open.returncode != 0:
                    break
            break
        time.sleep(0.25)

    for i in range(90):
        if proc.poll() is not None:
            raise RuntimeError(f"Editor exited with status {proc.returncode}")
        if send.is_fifo() and receive.is_fifo():
            break
        time.sleep(1)
    else:
        raise RuntimeError("Audacity did not start its test pipe")

    with open(send, "w", buffering=1) as commands, open(receive, "rb", buffering=0) as results:
        def command(s):
            print(s, flush=True)
            commands.write(s + "\n")
            data = b""
            deadline = time.monotonic() + 25
            while time.monotonic() < deadline:
                if not select.select([results], [], [], 1)[0]:
                    continue
                chunk = os.read(results.fileno(), 4096)
                if not chunk:
                    break
                data += chunk
                if b"BatchCommand finished:" in data and data.endswith(b"\n\n"):
                    break
            if b"BatchCommand finished: OK" not in data:
                raise RuntimeError(f"{s}: {data!r}")
            return data

        command(f'Import2: Filename="{source}"')
        command("SelectAll:")
        command("Reverse:")
        command(f'SaveProject2: Filename="{project}"')
        command("Close:")
        assert project.read_bytes()[:16] == b"SQLite format 3\0"
        command(f'OpenProject2: Filename="{project}"')
        command("SelectAll:")
        command(f'Export2: Filename="{output}" NumChannels=1')
        with wave.open(str(output), "rb") as w:
            assert w.getframerate() == 44100 and w.getnframes() == 44100
            assert w.getnchannels() == 1 and w.getsampwidth() == 2
            samples = struct.unpack("<44100h", w.readframes(44100))
        with wave.open(str(source), "rb") as w:
            reference = struct.unpack("<44100h", w.readframes(44100))[::-1]
        assert max(abs(a - b) for a, b in zip(samples, reference)) <= 8
        print("Verified WAV import, reverse edit, AUP3 save/reopen and edited WAV export.")
except BaseException:
    subprocess.run(["xwininfo", "-root", "-tree"], check=False)
    print((config / "audacity.cfg").read_text()[:5000])
    raise
finally:
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
