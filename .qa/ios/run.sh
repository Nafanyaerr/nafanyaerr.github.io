#!/usr/bin/env bash
set -euo pipefail
qa_root="$(cd "$(dirname "$0")" && pwd)"
output="${SAFARI_QA_OUTPUT:-${RUNNER_TEMP:-${TMPDIR:-/tmp}}/safari-native-evidence}"
mkdir -p "$output"
xcodebuild -version

udid="${1:-}"
if [[ -z "$udid" ]]; then
  # Prefer the latest installed iOS 18 runtime, then the newest available iOS.
  xcrun simctl list devices available -j > "$output/devices.json"
  udid="$(python3 - "$output/devices.json" <<'PY'
import json, re, sys
items = []
with open(sys.argv[1]) as source:
    devices = json.load(source)["devices"]
for runtime, group in devices.items():
    release = re.search(r"[.]iOS-(\d+)-(\d+)(?:-(\d+))?$", runtime)
    if not release:
        continue
    version = tuple(int(part or "0") for part in release.groups())
    for device in group:
        if device["name"].startswith("iPhone") and device.get("isAvailable", True):
            items.append(((version[0] == 18, version, device["state"] == "Booted",
                           device["name"] == "iPhone 16 Pro", device["name"]), device["udid"]))
if not items:
    sys.exit("No available iPhone simulator")
print(max(items)[1])
PY
)"
fi

echo "MobileSafari simulator: $udid"
xcrun simctl bootstatus "$udid" -b
trap 'xcrun simctl io "$udid" screenshot "$output/simulator.png" || true' EXIT
xcrun simctl openurl "$udid" https://afonina.uk/contact.html || true
xcodebuild test -project "$qa_root/SafariQA.xcodeproj" -scheme SafariQA \
  -destination "platform=iOS Simulator,id=$udid" -parallel-testing-enabled NO \
  -resultBundlePath "$output/Safari.xcresult" -derivedDataPath "${RUNNER_TEMP:-${TMPDIR:-/tmp}}/safari-native-derived" \
  -only-testing:SafariTests/SafariTests/testContactHistoryAndProject
