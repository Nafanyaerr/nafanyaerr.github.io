import base64
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

url = "https://afonina.uk/about.html#about-making"
target = "#about-making a[href$='578-11133.webp']"
host = "http://127.0.0.1:7800"
session = ""
def call(method, path, data=None):
    req = urllib.request.Request(host + session + path, method=method, headers={"Content-Type":"application/json"}, data=None if data is None else json.dumps(data).encode())
    try:
        with urllib.request.urlopen(req, timeout=100) as response:
            return json.load(response)["value"]
    except urllib.error.HTTPError as error:
        raise RuntimeError(error.read().decode()) from error

def js(code):
    return call("POST","/execute/sync",{"script":code,"args":[]})

def touch(element):
    rect = js("const r = document.querySelector("+json.dumps(element)+").getBoundingClientRect(); const x=r.left+r.width/2,y=r.top+r.height/2; return [Math.round(x),Math.round(y),!!document.elementFromPoint(x,y)?.closest("+json.dumps(element)+")]")
    assert rect[2],("Target not at expected screen position",rect)
    call("POST","/actions",{"actions":[{"type":"pointer","id":"finger","parameters":{"pointerType":"touch"},"actions":[{"type":"pointerMove","duration":0,"origin":"viewport","x":rect[0],"y":rect[1]},{"type":"pointerDown","button":0},{"type":"pause","duration":55},{"type":"pointerUp","button":0}]}]})

def wait(test, timeout=12):
    end = time.monotonic()+timeout
    while time.monotonic()<end:
        result = js(test)
        if result: return result
        time.sleep(.04)
    raise RuntimeError("Timed out: "+test)

try:
    caps = {"browserName":"Safari","platformName":"iOS","safari:useSimulator":True,"safari:deviceUDID":os.environ["UDID"]}
    info = call("POST","/session",{"capabilities":{"alwaysMatch":caps}})
    session = "/session/"+info["sessionId"]
    print("Native session",info,flush=True)
    call("POST","/url",{"url":url})
    wait("return document.readyState==='complete' && document.querySelector('dialog')")
    js("document.querySelector("+json.dumps(target)+").scrollIntoView({behavior:'instant',block:'center'})")
    touch(target)
    wait("return document.querySelector('dialog').open")
    touch(".case-lightbox-close")
    wait("return !document.querySelector('dialog').open")
    js("""window.__qa={events:[],landscape:null}; const q=window.__qa;
        for (const k of ['pointerdown','touchstart','pointerup','click','resize','orientationchange']){
          addEventListener(k,e=>q.events.push({event:k,time:performance.now(),trusted:e.isTrusted,pointer:e.pointerType,href:e.target?.closest?.('a')?.href}),{capture:true,passive:true});}
        function frame(){if(innerWidth>innerHeight && q.landscape===null){q.landscape=performance.now();return;} requestAnimationFrame(frame);} frame();""")
    assert js("return innerWidth<innerHeight")
    subprocess.run(["./shortcut","left"],check=True)
    wait("return window.__qa.landscape!==null && innerWidth>innerHeight",8)
    touch(target)
    wait("return document.querySelector('dialog').open && document.querySelector('.case-lightbox-image').naturalWidth>0")
    result=js("""return {...window.__qa,photo:document.querySelector('.case-lightbox-image').currentSrc,caption:document.querySelector('.case-lightbox-caption').innerText,ua:navigator.userAgent,url:location.href,viewport:[innerWidth,innerHeight]}""")
    Path("evidence/result.json").write_text(json.dumps(result,indent=2))
    Path("evidence/after-one-touch.png").write_bytes(base64.b64decode(call("GET","/screenshot")))
    print("RESULT",result)
    events=[e for e in result["events"] if e["event"]=="pointerdown"]
    assert len(events)==1 and events[0]["trusted"] and events[0]["pointer"]=="touch" and events[0]["href"].endswith("578-11133.webp")
    assert result["photo"].endswith("578-11133.webp") and "yarn" in result["caption"]
    print("SUCCESS trusted touch after landscape, ms",events[0]["time"]-result["landscape"])
finally:
    if session:
        try: print("Last page state",js("return [location.href,innerWidth,innerHeight,document.querySelector('dialog')?.open,window.__qa]"))
        finally: call("DELETE","")
