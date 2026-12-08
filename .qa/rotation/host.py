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
    item=dict(event=label,utc=time.time(),**fields)
    events.append(item)
    (out/"events.json").write_text(json.dumps(events,indent=2))
    print(item,flush=True)
def run(args):
    return subprocess.run([str(v) for v in args],check=True,capture_output=True,timeout=32).stdout
def state():
    return json.loads(run([host,"state"]))
def desktop(name):
    f=out/(name+".png")
    run(["screencapture","-x","-m","-t","png",f])
    return f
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
                x=match["x"]*dx;y=match["y"]*dy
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
run([host,"right"])
time.sleep(1)
calibrate("03-portrait-before-rotation",False)
video=subprocess.Popen(["xcrun","simctl","io",device,"recordVideo","--codec=h264",str(out/"native.mov")],
                        stdout=subprocess.DEVNULL,stderr=open(out/"record.log","w"))
try:
    time.sleep(1)
    times=json.loads(run([host,"trial",win["x"],win["y"],win["w"],win["h"],x,y]))
    note("One mouse down and up on Simulator after rotation",**times)
    time.sleep(.5)
    result=desktop("04-after-single-tap-host")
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
