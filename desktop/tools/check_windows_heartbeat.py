"""Time responses from the unmodified installed GUI in a separate process."""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import statistics
import subprocess
import tempfile
import time

def main():
    if os.name != "nt" or os.getenv("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Requires the disposable Windows GUI runner")
    user = ctypes.windll.user32
    user.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    user.FindWindowW.restype = wintypes.HWND
    user.SendMessageTimeoutW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
                                          wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t)]
    user.IsWindowVisible.argtypes = [wintypes.HWND]
    user.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    exe = Path(os.environ["LOCALAPPDATA"]) / "Programs/AirCursor/AirCursor.exe"
    for index in range(6):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            Path(profile,"settings.json").write_text(json.dumps(dict(restore=False,auto_switch=False,start_fullscreen=False)))
            started = time.perf_counter()
            gui = subprocess.Popen([str(exe)], env=dict(os.environ, AIRCURSOR_HOME=profile))
            hwnd = None
            try:
                while time.perf_counter()-started < 10:
                    h = user.FindWindowW(None,"AirCursor")
                    if h and user.IsWindowVisible(h):
                        hwnd = h
                        break
                    time.sleep(0.025)
                assert hwnd, "Installed workspace did not appear"
                opened = time.perf_counter()
                gaps = []
                while time.perf_counter()-opened < 9:
                    begin = time.perf_counter()
                    result = ctypes.c_size_t()
                    if not user.SendMessageTimeoutW(hwnd, 0, 0, 0, 2, 4500, ctypes.byref(result)):
                        raise RuntimeError(f"Launch {index+1}: GUI stopped acknowledging Windows messages")
                    gaps.append((time.perf_counter()-begin)*1000)
                    time.sleep(0.035)
                print(json.dumps(dict(launch=index+1,first_visible_ms=round((opened-started)*1000,1),
                    samples=len(gaps),median_message_ms=round(statistics.median(gaps),3),
                    max_message_ms=round(max(gaps),2))), flush=True)
            finally:
                if hwnd:
                    user.PostMessageW(hwnd, 0x10, 0, 0)
                gui.wait(timeout=15)
                end = time.monotonic()+8
                while user.FindWindowW(None,"AirCursor") and time.monotonic()<end:
                    time.sleep(0.1)
                if user.FindWindowW(None,"AirCursor"): raise RuntimeError("AirCursor did not exit")
if __name__ == "__main__":
    main()
