#!/bin/bash
set -euo pipefail
adb install apk/AirCursor.apk
adb install tests/*.apk
adb shell am instrument -w com.aircursor.test/androidx.test.runner.AndroidJUnitRunner | tee studio-test.txt
grep -F 'OK (1 test)' studio-test.txt
python3 tools/mobile-audio/check-home.py
