import json
import subprocess
import sys

data = json.loads(subprocess.check_output(["xcrun", "simctl", "list", "devices", "available", "-j"]))
options = []
for version, devices in data["devices"].items():
    if ".iOS-" not in version: continue
    for d in devices:
        if d["name"] == "iPhone 16 Pro":
            options.append((version.endswith("iOS-18-6"), version, d["name"], d["udid"]))
entry = max(options)
print("Chosen", entry, file=sys.stderr)
print(entry[-1])
