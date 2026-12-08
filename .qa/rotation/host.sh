#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
export OUT="$RUNNER_TEMP/tap-evidence"
mkdir -p "$OUT"
xcode="$(ls -d /Applications/Xcode_26*.app | sort -V | tail -1)"
export DEVELOPER_DIR="$xcode/Contents/Developer"
export UDID="$(xcrun simctl list devices available -j | python3 -c 'import json,sys;print(next(d["udid"] for k,group in json.load(sys.stdin)["devices"].items() if k.endswith("iOS-18-6") for d in group if d["name"]=="iPhone 16 Pro"))')"
swiftc "$HERE/HostInput.swift" -o "$RUNNER_TEMP/hostinput" &
compile_pid=$!
xcrun simctl boot "$UDID" || true
open -a "$DEVELOPER_DIR/Applications/Simulator.app" --args -CurrentDeviceUDID "$UDID"
wait "$compile_pid"
for i in $(seq 1 45); do
  if "$RUNNER_TEMP/hostinput" state >"$OUT/window.json"; then break; fi
  sleep 1
done
cat "$OUT/window.json"
python3 -c 'import json,sys;v=json.load(open(sys.argv[1]));assert v["eventAccess"],"No macOS permission to post mouse/keyboard events"' "$OUT/window.json"
screencapture -x -m -t png "$OUT/00-native-session.png"
(
 python3 -m venv "$RUNNER_TEMP/host-venv"
 "$RUNNER_TEMP/host-venv/bin/pip" -q install opencv-python-headless==4.11.0.86
 swiftc "$HERE/ReadLabels.swift" -o "$RUNNER_TEMP/readshot"
 curl -fsSL --retry 3 https://afonina.uk/assets/about/578-11133.webp -o "$RUNNER_TEMP/yarn.webp"
) &
prep=$!
xcrun simctl bootstatus "$UDID" -b
xcrun simctl openurl "$UDID" 'https://afonina.uk/about.html#about-making'
wait "$prep"
cd "$HERE"
"$RUNNER_TEMP/host-venv/bin/python" -u host.py
