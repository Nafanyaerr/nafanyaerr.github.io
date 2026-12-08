#!/usr/bin/env bash
set -euo pipefail
adb shell pm path com.android.chrome
adb shell getprop ro.build.version.release
adb shell dumpsys package com.android.chrome | awk '/versionName=/ {print; exit}' || true
adb shell input keyevent KEYCODE_WAKEUP
adb shell wm dismiss-keyguard
adb shell am set-debug-app --persistent com.android.chrome
adb shell 'echo "chrome --no-first-run --no-default-browser-check --disable-fre --disable-search-engine-choice-screen" > /data/local/tmp/chrome-command-line'
adb shell am start -W -a android.intent.action.VIEW -d 'https://afonina.uk/' -p com.android.chrome
adb forward tcp:9222 localabstract:chrome_devtools_remote
python3 .github/qa/android-first-run.py
node .github/qa/android-check.cjs
