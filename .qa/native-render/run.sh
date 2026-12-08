#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$RUNNER_TEMP/native-ornaments"
mkdir -p "$OUT"
swiftc "$HERE/ReadScreenshot.swift" -o "$OUT/readshot"
xcrun simctl list devices available -j > "$OUT/devices.json"
udid="$(python3 - "$OUT/devices.json" <<'PY'
import json,re,sys
items=[]
for runtime, group in json.load(open(sys.argv[1]))['devices'].items():
    if '.iOS-' not in runtime:continue
    version=tuple(map(int,runtime.split('.iOS-')[1].split('-')))
    for d in group:
        if d['name'].startswith('iPhone') and d.get('isAvailable',True):
            items.append(((version[0]==18,version,d['name']=='iPhone 16 Pro'),d['udid'],d['name'],runtime))
best=max(items)
print('Using '+best[2]+' '+best[3],file=sys.stderr)
print(best[1])
PY
)"
xcrun simctl bootstatus "$udid" -b
OPENURL() { xcrun simctl openurl "$udid" "$1"; }
check_live() {
    local stage="$1" url="$2"
    echo "Opening $url in MobileSafari"
    for attempt in 1 2 3 4; do
        OPENURL "$url"
        sleep 8
        xcrun simctl io "$udid" screenshot "$OUT/$stage-$attempt.png"
        "$OUT/readshot" "$OUT/$stage-$attempt.png" > "$OUT/$stage.json"
        if python3 - "$stage" "$OUT/$stage.json" <<'PY'
import sys,json
kind=sys.argv[1]
s=json.load(open(sys.argv[2]))
text=' '.join(s['labels']).lower()
print(kind,'cyan',s['cyan'],'OCR:',text[:550],flush=True)
if kind=='home':
    ok=('selected work' in text or 'business phone platform' in text) and 'about' in text 
else:
    ok=s['cyan']>2000 and 'about' in text and ('history' in text or 'contact' in text)
sys.exit(0 if ok else 1)
PY
        then return 0; fi
    done
    return 1
}
home_result=0
about_result=0
check_live home 'https://afonina.uk/#selected-work' || home_result=$?
check_live about 'https://afonina.uk/about.html#about-making' || about_result=$?
if [[ "$home_result" != "0" || "$about_result" != "0" ]]; then
    echo "MobileSafari screenshot evidence did not pass for both live pages."; exit 1
fi
echo "MobileSafari rendered both public afonina.uk URLs."
