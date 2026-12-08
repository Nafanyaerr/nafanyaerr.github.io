import base64
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
import cv2
from locate_photo import locate

udid = sys.argv[1]
page = "https://afonina.uk/about.html#about-making"
out = Path("evidence")
tmp = Path(os.environ["RUNNER_TEMP"])
events = []
def record(label, **values):
    events.append(dict(label=label, time=time.monotonic(), **values))
    print(json.dumps(events[-1]), flush=True)
    (out/"native-events.json").write_text(json.dumps(events, indent=2))

def req(port, path, body=None):
    payload = json.dumps(body).encode() if body is not None else None
    url = "http://127.0.0.1:" + str(port) + path
    request = urllib.request.Request(url, data=payload, headers={"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(request, timeout=240) as response:
            item = json.load(response)
        if isinstance(item.get("value"),dict) and item["value"].get("error"): raise RuntimeError(str(item)[:800])
        return item
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"{exc}: {exc.read().decode()[:1200]}") from exc
caps = {"platformName":"iOS", "appium:automationName":"XCUITest", "appium:udid":udid,
        "appium:autoLaunch":False, "appium:autoWebview":False,
        "appium:waitForIdleTimeout":0, "appium:settings[animationCoolOffTimeout]":0,
        "appium:usePreinstalledWDA":True, "appium:prebuiltWDAPath":os.environ["QA_WDA_PATH"],
        "appium:wdaLaunchTimeout":160000, "appium:wdaConnectionTimeout":160000,
        "appium:newCommandTimeout":600}
req(4723,"/session",{"capabilities":{"alwaysMatch":caps,"firstMatch":[{}]}})
session=req(8100,"/status")["sessionId"]
if not session:
    session=req(8100,"/session",{"capabilities":{"alwaysMatch":{"shouldWaitForQuiescence":False,"waitForIdleTimeout":0}}})["sessionId"]
record("Native WDA ready", model="iPhone 16 Pro", udid=udid)
def wda(path, body=None):
    return req(8100, "/session/"+session+path, body)["value"]
def navigate():
    subprocess.run(["xcrun","simctl","openurl",udid,page],check=True,timeout=30)
def photo_shot(tag, expected_landscape):
    raw = out/(tag+".png")
    subprocess.run(["xcrun","simctl","io",udid,"screenshot",str(raw)],check=True,timeout=30)
    frame=cv2.imread(str(raw))
    upright=frame.shape[1]>frame.shape[0]
    candidates=[raw]
    if upright!=expected_landscape:
        candidates=[]
        for name, rotation in [("cw",cv2.ROTATE_90_CLOCKWISE),("ccw",cv2.ROTATE_90_COUNTERCLOCKWISE)]:
            item=out/(tag+"-"+name+".png")
            cv2.imwrite(str(item),cv2.rotate(frame,rotation))
            candidates.append(item)
    for item in candidates:
        target=locate(item)
        if target and 0<target["x"]<target["screenWidth"] and 0<target["y"]<target["screenHeight"]:
            return item,target
    return raw,None
def labels(image):
    return json.loads(subprocess.check_output([str(tmp/"readshot"),str(image)]))["labels"]
def find(tag, landscape):
    for i in range(9):
        image,target=photo_shot(tag,landscape)
        if target:
            record(tag, position=target)
            return image,target
        if i in [2,5]:
            record("Photo not yet in view", labels=labels(image))
            navigate()
        time.sleep(.5)
    raise RuntimeError("Cannot locate "+tag)
def orient(name):
    return wda("/orientation",{"orientation":name})
def tap(x,y):
    return wda("/wda/tap",{"x":x,"y":y})
navigate()
portrait_image,portrait=find("01-about-portrait",False)
assert portrait["width"]<portrait["screenWidth"]*.55
orient("LANDSCAPE")
landscape_img,target=find("02-landscape-calibrated",True)
assert target["width"]<target["screenWidth"]*.55
sc_size=wda("/window/size")
sx=target["screenWidth"]/max(sc_size["width"],sc_size["height"])
assert abs(sx-3)<.15,(sx,sc_size)
x,y=target["x"]/sx,target["y"]/sx
record("Calibrated native landscape coordinates",x=x,y=y,screen=sc_size,labels=labels(landscape_img))
orient("PORTRAIT")
navigate()
before,portrait=find("03-portrait-before-turn",False)
record("Before turn",native=wda("/orientation"),labels=labels(before),URL=page)
start=time.monotonic()
orient("LANDSCAPE")
orientation_return=time.monotonic()
tap_start=time.monotonic()
tap(x,y)
tap_return=time.monotonic()
record("Sole native tap after rotation",rotation_duration_s=orientation_return-start,
       rotation_ack_to_request_ms=(tap_start-orientation_return)*1000, tap_round_trip_s=tap_return-tap_start)
for i in range(4):
    after,shown=photo_shot("04-after-single-tap-"+str(i),True)
    words=labels(after)
    record("After single tap",labels=words,position=shown)
    visible=" ".join(words).lower()
    if shown and ("holding" in visible or "glasses" in visible or "yarn" in visible) and "close" in visible:
        record("PASS",reason="Native landscape capture shows the portrait, caption and Close after a single coordinate tap")
        break
    time.sleep(.5)
else:
    raise RuntimeError("Dialog could not be confirmed after a single native tap")
