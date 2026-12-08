import re
import time
import subprocess
import xml.etree.ElementTree as ET

def adb(*args):
    return subprocess.run(["adb", *args], capture_output=True, text=True, timeout=15)

for attempt in range(12):
    time.sleep(1)
    adb("shell", "uiautomator", "dump", "/sdcard/android-qa-ui.xml")
    ui = adb("shell", "cat", "/sdcard/android-qa-ui.xml").stdout
    if "<hierarchy" not in ui:
        continue
    nodes = list(ET.fromstring(ui).iter("node"))
    candidates = []
    for n in nodes:
        a = n.attrib
        rid = a.get("resource-id", "").split("/")[-1]
        label = a.get("text","").strip().lower()
        if rid in {"signin_fre_dismiss_button","terms_accept","negative_button","search_engine_dialog_done_button","ack_button","fre_continue_button","button_secondary","notice_acknowledge"} or label in {"use without an account","use chrome without an account","no thanks","not now","accept & continue","continue without an account","continue without signing in","got it"}:
            candidates.append(a)
    if candidates:
        a=candidates[0]
        x1,y1,x2,y2=map(int,re.findall(r"\d+",a["bounds"]))
        adb("shell","input","tap",str((x1+x2)//2),str((y1+y2)//2))
        print("Dismissed native setup:",a.get("text"),a.get("resource-id"),flush=True)
        continue
    if any("compositor_view_holder" in n.attrib.get("resource-id","") for n in nodes):
        break
    if attempt in (3,11):
        print("Setup screen:",[n.attrib.get("text","") for n in nodes if n.attrib.get("text","")][:14],flush=True)
