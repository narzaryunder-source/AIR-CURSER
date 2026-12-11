"""Exercise the real Ubuntu Audacity binary in an isolated graphical test session."""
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
(config / "audacity.cfg").write_text("""[Module]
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
send = Path(f"/tmp/scriptpipe.to.{uid}")
receive = Path(f"/tmp/scriptpipe.from.{uid}")
try:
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
finally:
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
