"""Tap the distributed Android app on a clean emulator and capture its actual home screen."""
import re
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path


def shell(*args):
    return subprocess.check_output(["adb", "shell", *args], text=True)


def node(predicate):
    for _ in range(12):
        shell("uiautomator", "dump", "/sdcard/studio-test.xml")
        tree = ET.fromstring(shell("cat", "/sdcard/studio-test.xml"))
        for item in tree.iter("node"):
            if predicate(item):
                return item
        time.sleep(.5)
    raise RuntimeError("Control unavailable: " + repr([e.get("text") for e in tree.iter("node")]))


def tap(item):
    a, b, c, d = map(int, re.findall(r"\d+", item.get("bounds")))
    shell("input", "tap", str((a+c)//2), str((b+d)//2))


shell("am", "force-stop", "com.aircursor")
shell("am", "start", "-n", "com.aircursor/.MainActivity")
tap(node(lambda n: n.get("class") == "android.widget.EditText"))
shell("input", "text", "Studio")
shell("input", "keyevent", "4")
tap(node(lambda n: n.get("text") == "Continue"))
card = node(lambda n: n.get("text") == "Audacity")
Path("out").mkdir(exist_ok=True)
with open("out/AirCursor-Mobile-Home.png", "wb") as out:
    subprocess.run(["adb", "exec-out", "screencap", "-p"], stdout=out, check=True)
tap(card)
node(lambda n: n.get("text") == "Ubuntu 24.04 LTS")
print("Guest entry, mobile home rendering and first-install studio routing passed.")
