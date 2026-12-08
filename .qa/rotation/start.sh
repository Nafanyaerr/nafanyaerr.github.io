#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
export OUT="$RUNNER_TEMP/tap-evidence"
mkdir -p "$OUT" "$RUNNER_TEMP/axebin"
(
  url=https://github.com/lycorp-jp/sim-use/releases/download/v0.16.1/sim-use-v0.16.1.tar.gz
  cd "$RUNNER_TEMP/axebin"
  curl -fsSL --retry 3 "$url" -o sim-use.tar.gz
  echo '7669a9329b6f68aee4d2ff03d492c184446123733ae7009e3e246e6aa462022d  sim-use.tar.gz' | shasum -a 256 -c -
  tar -xzf sim-use.tar.gz
  codesign --verify ./sim-use
) &
tools_pid=$!
(
  python3 -m venv "$RUNNER_TEMP/vision-venv"
  "$RUNNER_TEMP/vision-venv/bin/pip" -q install 'opencv-python-headless==4.11.0.86'
  swiftc "$HERE/ReadLabels.swift" -o "$RUNNER_TEMP/readshot"
  curl -fsSL --retry 3 https://afonina.uk/assets/about/578-11133.webp -o "$RUNNER_TEMP/yarn.webp"
) &
vision_pid=$!
xcode="$(ls -d /Applications/Xcode_26*.app | sort -V | tail -1)"
if [ -n "$xcode" ]; then export DEVELOPER_DIR="$xcode/Contents/Developer"; fi
xcodebuild -version
xcrun simctl list devices available -j > "$RUNNER_TEMP/available.json"
export UDID="$(python3 - "$RUNNER_TEMP/available.json" <<'PY'
import json,sys
all_devices=json.load(open(sys.argv[1]))['devices']
for runtime, devices in all_devices.items():
    if runtime.endswith('iOS-18-6'):
        for device in devices:
            if device['name']=='iPhone 16 Pro' and device.get('isAvailable',True):
                print(device['udid']);sys.exit(0)
raise RuntimeError('iPhone 16 Pro iOS 18.6 unavailable')
PY
)"
xcrun simctl bootstatus "$UDID" -b
open -a "$(xcode-select -p | sed 's@/Contents/Developer$@@')/Contents/Developer/Applications/Simulator.app" --args -CurrentDeviceUDID "$UDID" || true
xcrun simctl openurl "$UDID" 'https://afonina.uk/about.html#about-making'
wait "$tools_pid"
wait "$vision_pid"
export SIMUSE="$RUNNER_TEMP/axebin/sim-use"
"$SIMUSE" --version
cd "$HERE"
"$RUNNER_TEMP/vision-venv/bin/python" -u test.py
