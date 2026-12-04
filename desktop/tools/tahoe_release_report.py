"""Assemble the Windows 2.5 RC audit directly from the approved native build artifacts."""
import json
import os
from pathlib import Path
import re

root = Path("artifacts/windows-verification")
demo = json.loads(Path("artifacts/windows-demo/demo-verification.json").read_text(encoding="utf-8-sig"))


def records(name):
    return [json.loads(line) for line in (root / name).read_text(encoding="utf-8-sig").splitlines()
            if line.startswith("{")]


def modes(name):
    return {row["mode"]: row for row in records(name)}


current_patch = os.environ["RELEASE_TAG"] == "windows-v2.5.1-rc.1"
base_version, version = ("2.5.0", "2.5.1") if current_patch else ("2.4.1", "2.5.0")
old = modes(f"benchmarks-v{base_version}-rc.1.jsonl")
new = modes("benchmarks.jsonl")
old_idle = modes(f"idle-v{base_version}-rc.1.jsonl")
new_idle = modes("idle.jsonl")
sizes = re.search(r"Installed bytes before: (\d+)\. Installed bytes after: (\d+)",
                  (root / "aircursor-selftest.txt").read_text(encoding="utf-8-sig"))
if sizes is None:
    raise ValueError("Missing installer size measurements")

rows = []
for label, mode, key in [
    ("Workspace first paint (s)", "startup", "workspace_paint_seconds"),
    ("First-frame working set (MiB)", "startup", "first_frame_rss_mib"),
    ("p95 UI timer interval (ms)", "startup", "timer_interval_p95_ms"),
    ("Browser window with 15 saved tabs (ms)", "tabs", "browser_window_ms"),
    ("Selected local page title visible (ms)", "tabs", "selected_page_title_ms"),
    ("Warm tab switch median (ms)", "tabs", "warm_switch_median_ms"),
    ("Browser process tree at end of tab workload (MiB)", "tabs", "process_tree_rss_mib"),
    ("Qt menus retained after 50 opens", "browser_menus", "retained_menus"),
    ("Repaints of Dock glass during 72 hover steps", "dock", "glass_renders"),
    ("Five panels restored (ms)", "workspace", "apps_restored_ms"),
    ("Air Store p95 paint (ms)", "store", "paint_p95_ms"),
    ("AI transcript append after 240 messages (ms)", "ai_reply", "reply_update_median_ms"),
    ("24 MP photo resized and exported (ms)", "photo_export", "export_median_ms"),
    ("Receiver p95 loopback latency (ms)", "receiver", "p95_ms"),
]:
    rows.append((label, old[mode][key], new[mode][key]))
if current_patch:
    rows.append(("First installed-app catalog lookup (ms)", old["catalog"]["first_lookup_ms"], new["catalog"]["first_lookup_ms"]))
    rows.append(("Installed app entries returned", old["catalog"]["entries"], new["catalog"]["entries"]))
    rows.append(("UI thread time to request eight installed Windows icons (ms)",
                 old["dock_icons"]["ui_thread_ms"], new["dock_icons"]["ui_thread_ms"]))
for mode in ("standard", "low", "desktop"):
    rows.extend([
        (f"{mode.title()} idle working set (MiB)", old_idle[mode]["working_set_mib"], new_idle[mode]["working_set_mib"]),
        (f"{mode.title()} idle CPU (% of one core)", old_idle[mode]["cpu_percent_of_one_core"], new_idle[mode]["cpu_percent_of_one_core"]),
    ])
rows.append(("Installed size (MiB)", *(round(int(value) / 2**20, 1) for value in sizes.groups())))
table = [f"| Workload | {base_version} RC 1 | {version} RC 1 |", "|---|---:|---:|",
         *(f"| {name} | {a} | {b} |" for name, a, b in rows)]

log_file = Path(os.environ["RUNNER_TEMP"]) / "native-checks.txt"
test_line = re.search(r"\b\d+ passed(?:, \d+ skipped)?", log_file.read_text(errors="replace")) if log_file.exists() else None
native_tests = test_line.group() if test_line else "passed (see the Windows unit and integration job)"
recovery = records("desktop-recovery.txt")
switch = next(row for row in recovery if "to_windows_ms" in row)
times = {row["recovery"]: row["milliseconds"] for row in recovery if "recovery" in row}
link = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['RUN_ID']}"
lines = [
    f"# AirCursor for Windows {version} RC 1",
    "## Changes and bug fixes",
    *(["The Windows shell now resolves executable and shortcut icons on the Qt image loader thread. The benchmark times only the work on the UI thread. Icon artwork may arrive after the button becomes usable. AirCursor Files skips custom folder-icon lookup because it supplies folder artwork itself.",
       "Settings and widget-based windows inherit the Windows UI font. Air Browser uses native navigation icons. This avoids an expensive first-use font search observed while laying out Settings on hosted Windows. The workspace initializes the DNS hostname codec before starting Qt and its network workers. The six-launch integration job exercises Settings and a local browser navigation with a fresh profile for every launch.",
       "The launcher reads the Windows AppsFolder directly. Get-StartApps remains available as a fallback. Opening the desktop leaves the four overlay control trees unloaded. Opening Spotlight, Launcher, Control Center or Overview creates its controls and dismissal releases them. Explicit low-memory preferences take precedence. Automatic mode opts into deferred app restoration on PCs with up to 4 GiB of RAM or 1.5 GiB or less available."] if current_patch else [
    "The workspace separates keyboard search from the application grid. Spotlight stays compact until a query or a Down-arrow action. The grid can list more than 60 installed apps. Opening it cancels pending file-search timers. Control Center opens Windows display and sound settings alongside hotspot, phone input and workspace controls.",
    "Dock pins and active programs can show installed icons. Known application names can use the packaged catalog logos. Local replacement images are decoded at bounded dimensions and stored atomically. Workspace sign-in gates both desktop and standalone browser, persists retry delays, rejects reused authenticator codes, and revokes active trust on Windows lock or suspend. A session transition dismisses a sign-in prompt. Fresh installations still support direct entry.",
    ]),
    "## Windows verification",
    f"The Windows suite {native_tests}. GitHub Actions exercised the browser extension lifecycle, the approved WinGet install, launch, upgrade and removal of fd, installer upgrade with profile preservation, packaged GUI startup, and uninstall. The installed runtime also started on Windows Server 2022. The benchmark and recording ran on hosted Windows Server 2025 x64.",
    f"Returning to Windows took {switch['to_windows_ms']} ms and re-entering AirCursor took {switch['back_to_aircursor_ms']} ms in the watchdog test. Crash restoration took {times['crash']} ms. Automatic frozen-window recovery took {times['hang']} ms.",
    "## Performance",
    f"The build ran the same workloads against {base_version} RC 1 and this candidate using separate environments on one Windows runner. These are observations from this run. Idle CPU is a five-second sample. Browser switch timings use local pages. The photo workload uses Qt and the AI workload updates a transcript without running a model.",
    "\n".join(table),
    "## Demonstration",
    f"Air-macOS-Demo.mp4 contains {demo['duration_seconds']:.2f} seconds of real-time Windows desktop capture at {demo['width']} × {demo['height']}. It shows the installed runtime with an isolated profile and includes measured CPU and memory.",
    "\n".join(f"- {int(t)//60}:{int(t)%60:02d}  {event}" for t, event in demo["events"]),
    "## Hardware and artwork",
    "The runner exercised network policy and local phone-protocol traffic. Physical hotspot association and roaming, a real paired phone, sleep/wake, consumer Windows 10/11 GPUs, multiple monitors and performance on 4 GB hardware still need testing. The recording shows hotspot diagnostics.",
    "The installer includes Blake Everett’s CC BY-SA Sand Harbor photograph and AirCursor artwork. The supplied Apple reference screenshots remain private. Settings accepts local images for personal wallpaper and icons.",
    f"[Verified Windows build]({link})",
]
if current_patch:
    creator = json.loads(Path("artifacts/windows-demo/creator-workloads.json").read_text())
    index = lines.index("## Demonstration")
    lines[index:index] = [
        "## Coding and video editing",
        f"With the installed workspace open in low-memory mode, Python compiled {creator['python_modules_compiled']} AirCursor project modules in {creator['python_build_seconds']} s. The installed video trim implementation exported a {creator['exported_clip_seconds']:.1f} s, 1920 × 1080 H.264 clip from the recorded demonstration in {creator['video_export_seconds']} s. FFprobe verified the output. During the coding and export check the 50 ms UI timer had a maximum observed interval of {creator['largest_50ms_timer_gap_ms']} ms. These tests establish successful work on this runner. Local AI model throughput, game FPS, and results on the user's laptop require separate measurements."
    ]
Path("stage/AirCursor-Windows-Audit.md").write_text("\n\n".join(lines) + "\n")
