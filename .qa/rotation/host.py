import json
import os
from pathlib import Path
import signal
import subprocess
import time
import cv2
from match_host import locate

out=Path(os.environ["OUT"])
temp=Path(os.environ["RUNNER_TEMP"])
device=os.environ["UDID"]
host=str(temp/"hostinput")
events=[]
def note(label,**fields):
    item={"event":label,"recordedAt":time.time(),**fields}
    events.append(item)
    (out/"events.json").write_text(json.dumps(events,indent=2))
    print(item,flush=True)
def run(args):
    result=subprocess.run([str(v) for v in args],capture_output=True,timeout=45)
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace")+str(args[0:2]))
    return result.stdout
def state():
    return json.loads(run([host,"state"]))
def desktop(name):
    f=out/(name+".png")
    run(["screencapture","-x","-m","-t","png",f])
    return f
def patch(x,y,name):
    # Capture the real 48pt patch at the input coordinate. Warm the same capture
    # during calibration; the measured tap waits only for the first pixel match.
    f=out/(name+".png")
    region=f"-R{round(x)-24},{round(y)-24},48,48"
    run(["screencapture","-x",region,f])
    return cv2.imread(str(f),cv2.IMREAD_GRAYSCALE)
def calibrate(name,landscape):
    limit=time.monotonic()+55
    while time.monotonic()<limit:
        win=state()
        f=desktop(name)
        if (win["w"]>win["h"])==landscape:
            match=locate(f)
            if match:
                # Quartz Event coordinates are in points, screenshots in pixels.
                dx=win["displayWidth"]/match["screenWidth"];dy=win["displayHeight"]/match["screenHeight"]
                x=match["x"]*dx
                # In landscape the sticky menu covers the top of this image.
                # Hit the visible yarn, well inside the lower half of the photo.
                y=(match["y"]+(match["height"]*.21 if landscape else 0))*dy
                if win["x"]<x<win["x"]+win["w"] and win["y"]<y<win["y"]+win["h"]:
                    note(name,window=win,photo=match,target=[x,y])
                    return win,x,y,match
        time.sleep(.4)
    raise RuntimeError("Did not find visible portrait in "+name)
def cropped(file, coords, outname):
    img=cv2.imread(str(file))
    win=coords
    sx=img.shape[1]/win["displayWidth"];sy=img.shape[0]/win["displayHeight"]
    x0,y0=max(0,int(win["x"]*sx)),max(0,int(win["y"]*sy))
    x1,y1=int((win["x"]+win["w"])*sx),int((win["y"]+win["h"])*sy)
    cv2.imwrite(str(outname),img[y0:y1,x0:x1])

calibrate("01-green-glasses-portrait",False)
run([host,"left"])
time.sleep(1)
win,x,y,cal=calibrate("02-landscape-calibration",True)
template=patch(x,y,"02-target-patch")
run([host,"right"])
time.sleep(1)
calibrate("03-portrait-before-rotation",False)
video=subprocess.Popen(["xcrun","simctl","io",device,"recordVideo","--codec=h264",str(out/"native.mov")],
                        stdout=subprocess.DEVNULL,stderr=open(out/"record.log","w"))
try:
    time.sleep(1)
    tool=subprocess.Popen([host,"trial",*map(str,[win["x"],win["y"],win["w"],win["h"],x,y])],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    marker=out/"landscape-frame.json"
    until=time.monotonic()+18
    while not marker.exists() and time.monotonic()<until and tool.poll() is None:time.sleep(.007)
    target=json.loads(marker.read_text())
    for attempt in range(12):
        shot_begin=time.monotonic()
        tile=patch(target["x"],target["y"],"03-visible-target-at-tap")
        t=cv2.resize(tile,(48,48))
        pattern=cv2.resize(template,(48,48))[5:-5,5:-5]
        score=cv2.minMaxLoc(cv2.matchTemplate(t,pattern,cv2.TM_CCOEFF_NORMED))[1]
        if score>.82 and t.std()>12:
            (out/"photo-visible").touch()
            note("Photo pixels confirmed at the input point",score=score,captureSeconds=time.monotonic()-shot_begin)
            break
    receipt,problem=tool.communicate(timeout=26)
    if tool.returncode:raise RuntimeError(problem.decode(errors="replace"))
    (out/"tap-timing.json").write_bytes(receipt)
    time.sleep(.5)
    result=desktop("04-after-single-tap-host")
    times=json.loads(receipt)
    note("One mouse down and up on Simulator after rotation",**times)
    crop=out/"05-actual-device-window.png"
    cropped(result,state(),crop)
    native=out/"06-ios-framebuffer.png"
    run(["xcrun","simctl","io",device,"screenshot",native])
    upright=out/"07-ios-upright.png"
    framebuffer=cv2.imread(str(native))
    for angle in [None,cv2.ROTATE_90_CLOCKWISE,cv2.ROTATE_90_COUNTERCLOCKWISE]:
        pic=cv2.rotate(framebuffer,angle) if angle is not None else framebuffer
        if pic.shape[1]<=pic.shape[0]:continue
        cv2.imwrite(str(upright),pic)
        p=locate(upright)
        if p:break
    for file in [upright,crop]:
        if not file.exists():continue
        labels=json.loads(run([str(temp/"readshot"),file]))["labels"]
        text=" ".join(labels).lower()
        photo=locate(file)
        note("Verify portrait lightbox",source=file.name,text=text,photo=photo)
        if photo and "close" in text and any(word in text for word in ("yarn","glasses","holding")):
            note("PASS: first tap on portrait after rotation",visible_landscape_to_touch=times["down"]-times["landscapeWindow"])
            break
    else:raise AssertionError("Could not verify the correct lightbox with a close control after one click")
finally:
    if video.poll() is None:
        video.send_signal(signal.SIGINT)
        try:video.wait(timeout=8)
        except subprocess.TimeoutExpired:video.terminate()
