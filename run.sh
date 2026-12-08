#!/usr/bin/env bash
set -eu
mkdir -p evidence
swiftc RotateSimulator.swift -o shortcut >evidence/shortcut-build.log 2>&1 &
compile_pid=$!
sudo -n /usr/bin/safaridriver --enable >evidence/enable.log 2>&1 &
xcrun simctl list devices available -j > devices.json
UDID=$(python3 - <<'PY'
import json
d=json.load(open('devices.json'))['devices']
print(next(device['udid'] for runtime, devices in d.items() if runtime.endswith('.iOS-18-6') for device in devices if device['name']=='iPhone 16 Pro'))
PY
)
export UDID
echo "Booting iPhone simulator at $(date -u)"
xcrun simctl bootstatus "$UDID" -b > evidence/boot.log
echo "Simulator booted at $(date -u)"
wait "$compile_pid"
for prop in WebKitDeveloperExtrasEnabledPreferenceKey WebKitJavaScriptEnabled SafariWebInspectorEnabled AllowRemoteAutomation; do
  xcrun simctl spawn "$UDID" defaults write com.apple.mobilesafari "$prop" -bool true
done
xcrun simctl spawn "$UDID" defaults write com.apple.webinspectord RemoteInspectionEnabled -bool true
xcrun simctl spawn "$UDID" defaults write com.apple.webinspectord RemoteAutomationEnabled -bool true
open -a "$(xcode-select -p)/Applications/Simulator.app" --args -CurrentDeviceUDID "$UDID"
echo "Opening SafariDriver at $(date -u)"
/usr/bin/safaridriver --diagnose --port 7800 > evidence/safaridriver.log 2>&1 &
for try in {1..40}; do curl -fsS http://127.0.0.1:7800/status && break; sleep 0.5; done
python3 -u check.py
