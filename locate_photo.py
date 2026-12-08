import cv2
import numpy as np
import os
from pathlib import Path
temp=Path(os.environ['RUNNER_TEMP'])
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

