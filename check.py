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
session = ""
folder = Path("evidence")


def call(method, path, data=None):
    request = urllib.request.Request(
        "http://127.0.0.1:7800" + session + path, method=method,
        headers={"Content-Type": "application/json"},
        data=None if data is None else json.dumps(data).encode(),
    )
    try:
        with urllib.request.urlopen(request, timeout=160) as response:
            return json.load(response)["value"]
    except urllib.error.HTTPError as error:
        raise RuntimeError(error.read().decode()) from error


def js(script):
    return call("POST", "/execute/sync", {"script": script, "args": [target]})


def record(name, result):
    (folder / (name + ".json")).write_text(json.dumps(result, indent=2))
    print(name, result, flush=True)


def wait(script, seconds=20):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        result = js(script)
        if result:
            return result
        time.sleep(.03)
    raise RuntimeError("Timeout waiting for " + script)


def screenshot(name):
    (folder / (name + ".png")).write_bytes(base64.b64decode(call("GET", "/screenshot")))


state = """
    return {url:location.href, viewport:[innerWidth,innerHeight], y:scrollY,
      open:document.querySelector('#case-image-viewer')?.open,
      image:document.querySelector('.case-lightbox-image')?.currentSrc,
      caption:document.querySelector('.case-lightbox-caption')?.innerText,
      width:document.querySelector('.case-lightbox-image')?.naturalWidth,
      ua:navigator.userAgent, qa:window.__qa};
"""


try:
    caps = {"browserName":"Safari", "platformName":"iOS", "safari:useSimulator":True,
            "safari:deviceUDID":os.environ["UDID"]}
    print("Requesting native iOS session", flush=True)
    info = call("POST", "/session", {"capabilities":{"alwaysMatch":caps}})
    session = "/session/" + info["sessionId"]
    record("session", info)
    print("Opening live About", flush=True)
    call("POST", "/url", {"url":url})
    wait("return !!document.querySelector(arguments[0]) && !!document.querySelector('#case-image-viewer')")
    assert js("return innerHeight > innerWidth")
    js("document.querySelector(arguments[0]).scrollIntoView({block:'center',behavior:'instant'})")
    js("""
        const sel = arguments[0], q = window.__qa = {events:[],landscape:null, point:null};
        for (const kind of ['orientationchange','resize','pointerdown','touchstart','pointerup','touchend','click']) {
          addEventListener(kind,e=>q.events.push({event:kind,time:performance.now(),trusted:e.isTrusted,
            pointer:e.pointerType, x:e.clientX, y:e.clientY, href:e.target?.closest?.('a')?.href}),
            {capture:true,passive:true});
        }
        const viewer=document.querySelector('#case-image-viewer');
        new MutationObserver(()=>{if(viewer.open && !q.opened)q.opened=performance.now()}).observe(viewer,{attributes:true,attributeFilter:['open']});
        function findPoint(){
          const el=document.querySelector(sel), r=el.getBoundingClientRect();
          const left=Math.max(0,r.left),right=Math.min(innerWidth,r.right);
          const top=Math.max(0,r.top),bottom=Math.min(innerHeight,r.bottom);
          if(right<=left||bottom<=top)return null;
          for(const ny of [.5,.75,.25,.9])for(const nx of [.5,.25,.75]){
             const x=Math.round(left+(right-left)*nx),y=Math.round(top+(bottom-top)*ny);
             if(document.elementFromPoint(x,y)?.closest(sel))return {x,y};
          }
          return null;
        }
        function frame(){
          if(innerWidth<=innerHeight){requestAnimationFrame(frame);return}
          if(q.landscape===null)q.landscape=performance.now();
          q.point=findPoint();
          if(!q.point && !q.positioned){q.positioned=performance.now();document.querySelector(sel).scrollIntoView({block:'center',behavior:'instant'});}
          if(!q.point){requestAnimationFrame(frame);return}
          q.viewport=[innerWidth,innerHeight];q.foundPoint=performance.now();
        }
        requestAnimationFrame(frame);
    """)
    record("portrait", js(state))
    print("Physically rotating Simulator.app", flush=True)
    subprocess.run(["./shortcut", "left"], check=True, timeout=12)
    point = wait("return innerWidth > innerHeight && window.__qa.point", 25)
    print("Landscape viewport verified; touching", point, flush=True)
    actions = [{"type":"pointerMove", "origin":"viewport", "duration":0, **point},
               {"type":"pointerDown","button":0}, {"type":"pause","duration":55},
               {"type":"pointerUp","button":0}]
    call("POST", "/actions", {"actions":[{"type":"pointer","id":"finger",
          "parameters":{"pointerType":"touch"}, "actions":actions}]})
    wait("return document.querySelector('#case-image-viewer').open && document.querySelector('.case-lightbox-image').naturalWidth>0", 8)
    result = js(state)
    record("first-touch", result)
    screenshot("after-first-touch")
    qa = result["qa"]
    for kind in ["touchstart", "pointerdown", "click"]:
        hits = [e for e in qa["events"] if e["event"]==kind]
        assert len(hits)==1 and hits[0]["trusted"] and hits[0]["href"].endswith("578-11133.webp"), (kind,hits)
    touch = next(e for e in qa["events"] if e["event"]=="pointerdown")
    assert touch["pointer"]=="touch" and result["image"].endswith("578-11133.webp") and "yarn" in result["caption"]
    print("SUCCESS; milliseconds after landscape", touch["time"]-qa["landscape"], flush=True)
except Exception:
    if session:
        try:
            record("failure-state", js(state))
            screenshot("failure")
        except Exception as err:
            print("Failure-state collection:", repr(err), flush=True)
    raise
finally:
    if session:
        call("DELETE","")
