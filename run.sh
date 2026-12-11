#!/usr/bin/env bash
set -eu
mkdir -p evidence
sudo -n /usr/bin/safaridriver --enable
xcrun simctl list devices available -j > devices.json
UDID=$(python3 - <<'PY'
import json,os
inventory=json.load(open('devices.json'))['devices']
family=os.environ['DEVICE']
candidates=[(device['name']=='iPhone 16 Pro' or 'iPad Pro 11' in device['name'],device['name'],device['udid'])
            for runtime,devices in inventory.items() if runtime.endswith('.iOS-18-6')
            for device in devices if device.get('isAvailable') and device['name'].startswith(family)]
print(max(candidates)[-1])
PY
)
export UDID
xcrun simctl bootstatus "$UDID" -b >evidence/boot.log
xcrun simctl list devices booted
for prop in WebKitDeveloperExtrasEnabledPreferenceKey WebKitJavaScriptEnabled SafariWebInspectorEnabled AllowRemoteAutomation; do
  xcrun simctl spawn "$UDID" defaults write com.apple.mobilesafari "$prop" -bool true
done
xcrun simctl spawn "$UDID" defaults write com.apple.webinspectord RemoteInspectionEnabled -bool true
xcrun simctl spawn "$UDID" defaults write com.apple.webinspectord RemoteAutomationEnabled -bool true
open -a "$(xcode-select -p)/Applications/Simulator.app" --args -CurrentDeviceUDID "$UDID"
/usr/bin/safaridriver --port 7800 >evidence/safaridriver.log 2>&1 &
for try in {1..40}; do curl -fsS http://127.0.0.1:7800/status && break; sleep 1; done
python3 -u check.py
