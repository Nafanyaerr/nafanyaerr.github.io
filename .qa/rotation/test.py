"""Match the pictured portrait in actual MobileSafari screenshots; one native touch after rotation."""
import datetime
import json
import os
from pathlib import Path
import subprocess
import time
import cv2
import numpy as np

out = Path(os.environ["OUT"])
temp = Path(os.environ["RUNNER_TEMP"])
url = "https://afonina.uk/about.html#about-making"
udid = os.environ["UDID"]
axe = os.environ["AXE"]
events = []
def note(what, **details):
    item = {"event": what, "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "monotonic": time.monotonic(), **details}
    events.append(item)
    (out / "events.json").write_text(json.dumps(events, indent=2))
    print(json.dumps(item), flush=True)

proc = subprocess.Popen([axe, "serve", "--udid", udid], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
def command(line, verbose=True):
    start = time.monotonic()
    proc.stdin.write(line + "\n"); proc.stdin.flush()
    response = json.loads(proc.stdout.readline())
    if verbose: note("HID receipt", command=line, duration_s=time.monotonic()-start, receipt=response)
    if response.get("didError"): raise RuntimeError(response)
    return response
ready = json.loads(proc.stdout.readline())
note("Ready iPhone 16 Pro on iOS 18.6", response=ready)

# Use the photo as a reference at three scales: the collage thumbnail shows few
# of the original high-frequency features, while the lightbox is almost full height.
reference = cv2.imread(str(temp / "yarn.webp"), cv2.IMREAD_GRAYSCALE)
assert reference is not None
sift = cv2.SIFT_create(nfeatures=4500, contrastThreshold=.015)
matcher = cv2.BFMatcher()
templates = []
for width in (110, 240, 480):
    pic = cv2.resize(reference, (width, round(width*reference.shape[0]/reference.shape[1])), interpolation=cv2.INTER_AREA)
    kp, desc = sift.detectAndCompute(pic,None)
    templates.append((pic.shape,kp,desc))
def locate(file):
    frame = cv2.imread(str(file),cv2.IMREAD_GRAYSCALE)
    target = cv2.resize(frame, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
    kp2, desc2=sift.detectAndCompute(target,None)
    found=[]
    if desc2 is not None:
        for (h,w),kp,desc in templates:
            matches=[m for pair in matcher.knnMatch(desc,desc2,k=2) if len(pair)==2 for m,n in [pair] if m.distance<.74*n.distance]
            if len(matches)<6: continue
            src=np.float32([kp[m.queryIdx].pt for m in matches])
            dest=np.float32([kp2[m.trainIdx].pt for m in matches])
            affine,inliers=cv2.estimateAffinePartial2D(src,dest,method=cv2.RANSAC,ransacReprojThreshold=2.5)
            if affine is None or int(inliers.sum())<6:continue
            if abs(affine[1,0])>max(.05,abs(affine[0,0])*.10) or affine[0,0]<=0: continue
            center = affine @ np.array([w*.5,h*.5,1.0])
            found.append((int(inliers.sum()),float(center[0]*2),float(center[1]*2),float(w*affine[0,0]*2),float(h*affine[0,0]*2)))
    if not found: return None
    hits,x,y,w,h=max(found)
    return {"hits":hits,"x":x,"y":y,"width":w,"height":h,"screenWidth":frame.shape[1],"screenHeight":frame.shape[0]}
def shot(filename):
    f=out/(filename+".png")
    command('screenshot --output "'+str(f)+'"',verbose=False)
    return f
def read(file):
    return json.loads(subprocess.check_output([str(temp/"readshot"),str(file)],text=True))
def touch(photo):
    # Native iPhone 16 Pro render scale is 3x.
    return command("tap -x %.2f -y %.2f" % (photo["x"]/3,photo["y"]/3))
def open_page():
    subprocess.run(["xcrun","simctl","openurl",udid,url],check=True)
def wait_photo(label,landscape=False):
    for i in range(10):
        f=shot(label)
        pos=locate(f)
        if pos and ((pos["screenWidth"]>pos["screenHeight"])==landscape) and 0<pos["x"]<pos["screenWidth"] and 0<pos["y"]<pos["screenHeight"]:
            note(label,position=pos)
            return f,pos
        if i in (2,6):
            print(read(f),flush=True)
            open_page()
        time.sleep(1)
    raise RuntimeError("Could not locate the portrait on "+label)
try:
    before, portrait=wait_photo("01-portrait-collage")
    assert "close" not in " ".join(read(before)["labels"]).lower()
    command("rotate left")
    time.sleep(1)
    landscape_file, target=wait_photo("02-landscape-calibration",True)
    assert "close" not in " ".join(read(landscape_file)["labels"]).lower()
    command("rotate right")
    time.sleep(1)
    open_page()
    before, portrait=wait_photo("03-portrait-before-rotation")
    opening=note("Rotate for measured trial")
    start=time.monotonic()
    command("rotate left",verbose=False)
    rotate_done=time.monotonic()
    tap_start=time.monotonic()
    response=touch(target)
    tap_done=time.monotonic()
    note("Exactly one tap in landscape", rotation_to_tap_done_s=tap_done-start,
         rotation_ack_to_tap_start_s=tap_start-rotate_done, rotation_ack_to_tap_done_s=tap_done-rotate_done)
    for tag in range(6):
        result=shot("04-after-one-tap-"+str(tag))
        labels=read(result)
        text=" ".join(labels["labels"]).lower()
        photo=locate(result)
        note("Verify lightbox",text=text, photo=photo)
        if photo and photo["screenWidth"]>photo["screenHeight"] and "close" in text and ("yarn" in text or "holding" in text or "glasses" in text):
            note("PASS: native landscape first tap opened the exact portrait")
            break
        time.sleep(.4)
    else: raise AssertionError("Lightbox was not confirmed after one native landscape tap")
finally:
    proc.stdin.close()
