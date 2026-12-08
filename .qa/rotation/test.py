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
simuse = os.environ["SIMUSE"]
rotation_backend = "sim-use"
touch_backend = "sim-use"
landscape_image_rotation = None
events = []
bridge = None
def bridge_command(cmd):
    (bridge/"ack").unlink(missing_ok=True)
    (bridge/"request").write_text(cmd)
    for _ in range(1400):
        if (bridge/"ack").exists(): return
        time.sleep(.015)
    raise RuntimeError("orientation bridge timed out "+cmd)
def note(what, **details):
    item = {"event": what, "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "monotonic": time.monotonic(), **details}
    events.append(item)
    (out / "events.json").write_text(json.dumps(events, indent=2))
    print(json.dumps(item), flush=True)

def command(line, verbose=True):
    global rotation_backend
    if line.startswith("rotate "):
        direction=line.split()[1]
        if rotation_backend=="xctest":
            return bridge_command(direction)
        if rotation_backend=="sim-use":
            begin=time.monotonic()
            log_file=out/("rotation-"+direction+".json")
            try:
                # The helper can start a persistent broker. Let the child write
                # to a file so the broker cannot keep subprocess stdout open.
                with log_file.open("w") as log:
                    subprocess.run([simuse,"ios","rotate","landscape-left" if direction=="left" else "portrait",
                                    "--device",udid,"--timeout","1","--json"],stdout=log,check=True,timeout=15)
                payload=log_file.read_text()
                if verbose: note("Native orientation",direction=direction,duration=time.monotonic()-begin,result=payload)
                return payload
            except (subprocess.SubprocessError, OSError) as err:
                if direction!="left" or measured:raise
                note("Calibrating with Simulator.app shortcut instead",error=str(err))
                rotation_backend="shortcut"
                # A timed-out orientation command could have sent its event.
                # Determine the current view before applying another toggle.
                if calibrated_orientation():
                    return
        subprocess.run([temp/"rotate-shortcut",direction],check=True,timeout=5)
        return
    start=time.monotonic()
    proc.stdin.write(line+"\n");proc.stdin.flush()
    response=json.loads(proc.stdout.readline())
    if verbose: note("HID receipt", command=line, duration_s=time.monotonic()-start, receipt=response)
    if response.get("didError"): raise RuntimeError(response)
    return response
proc=subprocess.Popen([os.environ["AXE"],"serve","--udid",udid],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
note("Ready iPhone 16 Pro on iOS 18.6",ready=json.loads(proc.stdout.readline()))
measured=False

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
    # Use the verified screenshot backend which binding normalises orientation.
    try:
        command('screenshot --output "'+str(f)+'"',verbose=False)
    except RuntimeError:
        subprocess.run(["xcrun","simctl","io",udid,"screenshot",str(f)],check=True,timeout=30)
    return f
def calibrated_orientation():
    f=shot("orientation-state")
    img=cv2.imread(str(f))
    return img.shape[1]>img.shape[0]
def read(file):
    return json.loads(subprocess.check_output([str(temp/"readshot"),str(file)],text=True))
def native_touch(x,y):
    native_cmd=[simuse,"ios","tap","-x",str(round(x,2)),"-y",str(round(y,2)),
                "--coordinate-space","native","--device",udid,"--json"]
    with (out/"native-touch.json").open("w") as log:
        return subprocess.run(native_cmd,stdout=log,check=True,timeout=18)
def touch(photo):
    # CoreSimulator's landscape-left UI point maps to a native framebuffer
    # coordinate (ui.y, height-ui.x). Bypass Safari's offscreen AX snapshot.
    x,y=photo["y"]/3,(photo["screenWidth"]-photo["x"])/3
    begin=time.monotonic()
    if touch_backend=="xctest":
        bridge_command("tap %.2f %.2f"%(photo["x"]/3,photo["y"]/3))
    else:
        native_touch(x,y)
    note("Single native touch delivered",x=x,y=y,backend=touch_backend,duration_s=time.monotonic()-begin)
def open_page():
    subprocess.run(["xcrun","simctl","openurl",udid,url],check=True)
def wait_photo(label,landscape=False):
    global landscape_image_rotation
    for i in range(10):
        f=shot(label)
        pos=locate(f)
        if landscape and cv2.imread(str(f)).shape[0]>cv2.imread(str(f)).shape[1]:
            raw=cv2.imread(str(f))
            for rot in [cv2.ROTATE_90_COUNTERCLOCKWISE,cv2.ROTATE_90_CLOCKWISE]:
                upright=out/(label+"-upright.png")
                cv2.imwrite(str(upright),cv2.rotate(raw,rot))
                candidate=locate(upright)
                if candidate:
                    pos=candidate;f=upright;landscape_image_rotation=rot;break
        if pos and ((pos["screenWidth"]>pos["screenHeight"])==landscape) and 0<pos["x"]<pos["screenWidth"] and 0<pos["y"]<pos["screenHeight"]:
            note(label,position=pos)
            return f,pos
        if i in (2,6):
            print(read(f),flush=True)
            open_page()
        time.sleep(1)
    raise RuntimeError("Could not locate the portrait on "+label)
def preview_and_close(label, portrait):
    touch(portrait)
    for i in range(6):
        s=read(shot(label+"-open"))
        close=next((k for k in s["items"] if k["text"].lower().strip().startswith("close")),None)
        if close:break
        time.sleep(.3)
    assert close and any("yarn" in text.lower() for text in s["labels"]),s
    touch(close)
    time.sleep(.4)
    f,p=wait_photo(label+"-closed")
    assert "close" not in " ".join(read(f)["labels"]).lower()
try:
    data=Path.home()/"Library/Developer/CoreSimulator/Devices"/udid/"data/Containers/Data/Application"
    for _ in range(180):
        ready=next(data.glob("*/tmp/safari-orientation-bridge/ready"),None)
        if ready:
            bridge=ready.parent; rotation_backend="xctest"; break
        time.sleep(.5)
    before, portrait=wait_photo("01-portrait-collage")
    assert portrait["width"] < portrait["screenWidth"]*.5
    # Warm native HID on an empty page margin before either landscape rotation.
    try:
        native_touch(12,120)
    except (subprocess.SubprocessError,OSError) as error:
        if bridge is None:raise
        note("Using native XCTest coordinate for the measured tap",reason=str(error))
        touch_backend="xctest"
    command("rotate left")
    time.sleep(1)
    if rotation_backend!="xctest" and not calibrated_orientation():
        rotation_backend="shortcut"
        command("rotate left")
        time.sleep(.6)
    landscape_file, target=wait_photo("02-landscape-calibration",True)
    assert target["width"] < target["screenWidth"]*.5
    command("rotate right")
    time.sleep(1)
    open_page()
    before, portrait=wait_photo("03-portrait-before-rotation")
    assert portrait["width"] < portrait["screenWidth"]*.5
    video=subprocess.Popen(["xcrun","simctl","io",udid,"recordVideo","--codec=h264",str(out/"single-tap.mov")],
                           stdout=subprocess.DEVNULL,stderr=open(out/"capture.log","w"))
    time.sleep(1.0)
    opening=note("Rotate for measured trial")
    measured=True
    start=time.monotonic()
    command("rotate left",verbose=False)
    rotate_done=time.monotonic()
    if rotation_backend=="shortcut":
        time.sleep(.48)
    tap_start=time.monotonic()
    response=touch(target)
    tap_done=time.monotonic()
    note("Exactly one tap in landscape", rotation_to_tap_done_s=tap_done-start,
         rotation_ack_to_tap_start_s=tap_start-rotate_done, rotation_ack_to_tap_done_s=tap_done-rotate_done)
    for tag in range(6):
        result=shot("04-after-one-tap-"+str(tag))
        if landscape_image_rotation is not None:
            raw=cv2.imread(str(result))
            if raw.shape[0]>raw.shape[1]:
                normalized=out/("04-upright-open-"+str(tag)+".png")
                cv2.imwrite(str(normalized),cv2.rotate(raw,landscape_image_rotation)); result=normalized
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
    import signal
    if "video" in globals() and video.poll() is None:
        video.send_signal(signal.SIGINT)
        try:video.wait(timeout=8)
        except subprocess.TimeoutExpired:video.terminate()
    proc.stdin.close()
    if bridge is not None:(bridge/"request").write_text("stop")
    print("Saved trial receipts to",out,flush=True)
