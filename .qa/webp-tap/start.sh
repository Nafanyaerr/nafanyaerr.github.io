#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
export OUT="$RUNNER_TEMP/tap-evidence"
mkdir -p "$OUT"
# Build the small host helpers with the runner's default macOS SDK while
# CoreSimulator starts with the Xcode supplying the verified iOS runtime.
(
  swiftc "$HERE/../rotation/HostInput.swift" -o "$RUNNER_TEMP/hostinput"
  swiftc "$HERE/../rotation/ReadLabels.swift" -o "$RUNNER_TEMP/readshot"
) &
compile=$!
(
  python3 -m venv "$RUNNER_TEMP/host-venv"
  "$RUNNER_TEMP/host-venv/bin/pip" -q install opencv-python-headless==4.11.0.86
  curl -fLsS --retry 3 https://afonina.uk/assets/about/578-11133.webp -o "$RUNNER_TEMP/about.webp"
  curl -fLsS --retry 3 https://afonina.uk/assets/home-refresh/academy-cover.webp -o "$RUNNER_TEMP/cover.webp"
) &
prep=$!
xcode="$(ls -d /Applications/Xcode_26*.app | sort -V | tail -1)"
export DEVELOPER_DIR="$xcode/Contents/Developer"
xcrun simctl list devices available -j > "$OUT/simulators.json"
export UDID="$(python3 - "$OUT/simulators.json" <<'PY'
import json,os,sys
devices=next(v for k,v in json.load(open(sys.argv[1]))["devices"].items() if k.endswith("iOS-18-6"))
if os.environ['DEVICE_FAMILY']=='iPhone':
    chosen=next(d for d in devices if d['name']=='iPhone 16 Pro')
else:
    tablets=[d for d in devices if d['name'].startswith('iPad') and ('11-inch' in d['name'] or '(A16)' in d['name'])]
    assert tablets,[d['name'] for d in devices]
    chosen=sorted(tablets,key=lambda d:('Pro' not in d['name'],d['name']))[0]
print(chosen['udid'])
print('Native device:', chosen['name'], 'iOS 18.6', file=sys.stderr)
json.dump({'name':chosen['name'],'runtime':'18.6','udid':chosen['udid']},open(os.path.join(os.environ['OUT'],'device.json'),'w'))
PY
)"
xcrun simctl boot "$UDID" || true
open -a "$DEVELOPER_DIR/Applications/Simulator.app" --args -CurrentDeviceUDID "$UDID"
xcrun simctl bootstatus "$UDID" -b
xcrun simctl openurl "$UDID" 'https://afonina.uk/about.html#about-making'
wait "$compile"
wait "$prep"
cd "$HERE"
"$RUNNER_TEMP/host-venv/bin/python" -u check.py
