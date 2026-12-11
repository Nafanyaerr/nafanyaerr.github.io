import json
import os
from pathlib import Path
import subprocess
import time

import cv2
import numpy as np

out=Path(os.environ["OUT"])
temp=Path(os.environ["RUNNER_TEMP"])
device=os.environ["UDID"]
host=temp/"hostinput"
events=[]

def log(event, **values):
    item={"event":event,"timestamp":time.time(),**values}
    events.append(item)
    (out/"events.json").write_text(json.dumps(events,indent=2))
    print(json.dumps(item),flush=True)

def cmd(args,timeout=60):
    result=subprocess.run([str(arg) for arg in args],capture_output=True,timeout=timeout)
    if result.returncode:
        raise RuntimeError(str(args[:2])+": "+result.stderr.decode(errors="replace"))
    return result.stdout

class PhotoMatcher:
    def __init__(self, source):
        reference=cv2.imread(str(source),cv2.IMREAD_GRAYSCALE)
        if reference is None:raise ValueError("Could not read "+str(source))
        self.sift=cv2.SIFT_create(nfeatures=6500,contrastThreshold=.014)
        self.brute=cv2.BFMatcher()
        self.templates=[]
        for w in (52,80,110,240,480,800):
            h=round(w*reference.shape[0]/reference.shape[1])
            thumb=cv2.resize(reference,(w,h),interpolation=cv2.INTER_AREA)
            points,desc=self.sift.detectAndCompute(thumb,None)
            if desc is not None:self.templates.append((w,h,points,desc))

    def find(self,frame):
        # Match on a smaller screenshot to handle Retina device buffers.
        ratio=min(.7,1200/max(frame.shape[:2]))
        gray=cv2.cvtColor(cv2.resize(frame,None,fx=ratio,fy=ratio,interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
        points,desc=self.sift.detectAndCompute(gray,None)
        if desc is None:return None
        best=None
        for w,h,kp,ref in self.templates:
            pairs=self.brute.knnMatch(ref,desc,k=2)
            matches=[a for pair in pairs if len(pair)==2 for a,b in [pair] if a.distance<.75*b.distance]
            if len(matches)<6:continue
            a=np.float32([kp[m.queryIdx].pt for m in matches])
            b=np.float32([points[m.trainIdx].pt for m in matches])
            transform,ok=cv2.estimateAffinePartial2D(a,b,method=cv2.RANSAC,ransacReprojThreshold=2.5)
            if transform is None or transform[0,0]<=0 or abs(transform[1,0])>max(.035,.08*transform[0,0]):continue
            count=int(ok.sum())
            if count<6 or (best and best['features']>=count):continue
            visible=b[ok.ravel().astype(bool)]/ratio
            # The median inlier is a visible point on the actual image even if
            # the fixed header obscures part of the estimated image rectangle.
            center=transform@np.array([w*.5,h*.5,1.])/ratio
            anchor=np.median(visible,axis=0)
            best=dict(features=count,center=center.tolist(),anchor=anchor.tolist(),
                      width=float(w*transform[0,0]/ratio),height=float(h*transform[0,0]/ratio))
        return best

def state():
    info=json.loads(cmd([host,"state"]))
    if not info["eventAccess"] or not info["captureAccess"]:raise RuntimeError("WindowServer input/capture unavailable")
    return info

def open_page(url):
    # SpringBoard sometimes times out handing the first URL to MobileSafari
    # after an otherwise complete cold boot. Reopen before collecting pixels.
    last=None
    for _ in range(3):
        try:
            cmd(["xcrun","simctl","openurl",device,url],timeout=90)
            return
        except (RuntimeError,subprocess.TimeoutExpired) as error:
            last=error
            print("Waiting for MobileSafari:",error,flush=True)
            time.sleep(2)
    raise RuntimeError("Could not open published URL in MobileSafari: "+str(last))

def desktop(label):
    path=out/(label+".png")
    cmd(["screencapture","-x","-m","-t","png",path])
    frame=cv2.imread(str(path))
    if frame is None:raise ValueError("No host screenshot")
    return frame

def viewport(frame,w):
    sx=frame.shape[1]/w["displayWidth"];sy=frame.shape[0]/w["displayHeight"]
    left=max(0,round(w["x"]*sx));top=max(0,round(w["y"]*sy))
    right=min(frame.shape[1],round((w["x"]+w["w"])*sx))
    bottom=min(frame.shape[0],round((w["y"]+w["h"])*sy))
    return frame[top:bottom,left:right],sx,sy,left,top

def calibrate(name,pic,url):
    deadline=time.monotonic()+185
    attempt=0
    while time.monotonic()<deadline:
        try:
            window=state()
            frame=desktop(name+"-before")
            crop,sx,sy,left,top=viewport(frame,window)
            match=pic.find(crop)
            if match:
                px,py=match["anchor"]
                x=(px+left)/sx;y=(py+top)/sy
                if (window["x"]+8<x<window["x"]+window["w"]-8
                    and window["y"]+60<y<min(window["displayHeight"],window["y"]+window["h"])-12):
                    log(name+" target visible",photo=match,target=[x,y],window=window)
                    cv2.imwrite(str(out/(name+"-visible-before.png")),crop)
                    return x,y
            if attempt in (4,10):
                cmd(["xcrun","simctl","openurl",device,url])
        except (RuntimeError,ValueError,subprocess.TimeoutExpired) as err:
            print("Waiting for actual Safari window:",err,flush=True)
        attempt+=1
        time.sleep(1)
    raise RuntimeError("Could not confirm "+name+" in the displayed Safari window")

def test(name,url,caption):
    open_page(url)
    time.sleep(2)
    pic=PhotoMatcher(temp/(name+".webp"))
    x,y=calibrate(name,pic,url)
    native_before=out/(name+"-ios-before.png")
    cmd(["xcrun","simctl","io",device,"screenshot",native_before])
    receipt=json.loads(cmd([host,"tap",x,y]))
    log(name+" single native tap",**receipt)
    time.sleep(.7)
    for i in range(3):
        file=out/(name+"-ios-after-"+str(i)+".png")
        cmd(["xcrun","simctl","io",device,"screenshot",file])
        image=cv2.imread(str(file))
        p=pic.find(image)
        labels=json.loads(cmd([temp/"readshot",file]))["labels"]
        text=" ".join(labels).lower()
        opaque=True
        background=None
        if name=="about" and os.environ.get("CHECK_BACKDROP")=="1" and p:
            h,w=image.shape[:2]
            # The two margins are inside the open dialog and outside the
            # image, Safari chrome, Close control, caption and home indicator.
            side=np.abs(np.arange(w)-p["center"][0])>p["width"]/2+7
            sample=image[int(.17*h):int(.88*h),side].astype(np.int16)
            background=float(np.mean(np.max(np.abs(sample-[245,249,250]),axis=2)<=4)) if sample.size else 0
            opaque=background>=.995
        log(name+" result",source=file.name,photo=p,text=text,solidMarginFraction=background)
        close=any(label.strip().lower()=="close" for label in labels)
        if p and close and opaque and (not caption or all(word in text for word in caption)):
            log("PASS "+name,caption=caption,features=p["features"])
            return
        time.sleep(1)
    raise AssertionError("Expected image and Close after the only tap on "+name)

log("Live MobileSafari",device=json.loads((out/"device.json").read_text()))
errors=[]
for name,url,caption in [
    ("about","https://afonina.uk/about.html#about-making",("green glasses","yarn")),
    ("cover","https://afonina.uk/tech-training.html",None),
]:
    if os.environ.get("CHECK_BACKDROP")=="1" and name!="about":continue
    try:
        test(name,url,caption)
    except Exception as err:
        log("FAIL "+name,error=str(err));errors.append(str(err))
if errors:raise SystemExit("; ".join(errors))
