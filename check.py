import base64
import json
import os
import time
import urllib.request
from pathlib import Path

base = "https://afonina.uk/"
prefix = ""
evidence = Path("evidence")
element = "element-6066-11e4-a52e-4f735466cecf"
results = []
errors = []

def call(method, route, body=None):
    req = urllib.request.Request("http://127.0.0.1:7800" + prefix + route, method=method,
        headers={"Content-Type":"application/json"}, data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(req, timeout=160) as resp:
        return json.load(resp)["value"]

def js(script, *args):
    return call("POST", "/execute/sync", {"script":script,"args":list(args)})

def wait(script, *args, seconds=25):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        value = js(script,*args)
        if value:
            return value
        time.sleep(.20)
    raise RuntimeError("Timed out: " + script)

def record(label, value):
    print(label, value, flush=True)
    results.append({"check":label,"value":value})
    (evidence/"checks.json").write_text(json.dumps(results,indent=2))

def shot(name):
    (evidence/(name+".png")).write_bytes(base64.b64decode(call("GET","/screenshot")))

def click(selector):
    obj = call("POST","/element",{"using":"css selector","value":selector})
    call("POST", "/element/"+obj[element]+"/click", {})

def page(filename):
    call("POST", "/url", {"url":base+filename})
    info = wait("return document.body && document.querySelector('main') && document.readyState==='complete' && [location.pathname,innerWidth,innerHeight,document.documentElement.scrollWidth]")
    record("page",info)
    assert info[3] <= info[1]+1 and (info[0] == "/"+filename or filename=="index.html" and info[0]=="/"), info

def preview(filename, selector, expected, size):
    page(filename)
    js("document.querySelector(arguments[0]).scrollIntoView({block:'center',behavior:'instant'})",selector)
    src=wait("const i=document.querySelector(arguments[0]+' img');return i.complete && i.naturalWidth && i.currentSrc",selector)
    record("WebP thumbnail",src)
    assert ".webp" in src
    js("window.qaClick=null;document.querySelector(arguments[0]).addEventListener('click',e=>window.qaClick={trusted:e.isTrusted,type:e.type},{once:true})",selector)
    click(selector)
    view=wait("const d=document.querySelector('#case-image-viewer'), i=d?.querySelector('.case-lightbox-image');return d?.open && i?.complete && i.naturalWidth && [i.currentSrc,i.naturalWidth,i.naturalHeight,window.qaClick]")
    record("native click opened full image",view)
    assert view[0].endswith(expected) and view[1:3]==size and view[3]["trusted"],view
    shot(filename+"-open")
    click('.case-lightbox-close')
    wait("return !document.querySelector('#case-image-viewer').open")

try:
    info=call("POST","/session",{"capabilities":{"alwaysMatch":{"browserName":"Safari","platformName":"iOS","safari:useSimulator":True,"safari:deviceUDID":os.environ["UDID"]}}})
    prefix="/session/"+info["sessionId"]
    record("Apple Mobile Safari",info["capabilities"])
    page("index.html")
    home="img[src*='home-frame501/callgrid-cover']"
    js("document.querySelector(arguments[0]).scrollIntoView({block:'center',behavior:'instant'})",home)
    card=wait("const i=document.querySelector(arguments[0]);return i.complete && i.naturalWidth && [i.currentSrc,i.getBoundingClientRect().width]",home)
    record("home WebP",card)
    assert ".webp" in card[0] and card[1]>0
    for args in [
        ("about.html","a[href$='bird-sketchbook.webp']","/assets/about/bird-sketchbook.webp",[1445,1088]),
        ("business-phone.html",".case-card-cover a[href$='callgrid-cover.webp']","/assets/home-frame501/callgrid-cover.webp",[3024,1964])
    ]:
        try:
            preview(*args)
        except Exception as exc:
            errors.append(str(exc))
            record("Interaction failure on "+args[0],str(exc))
            shot(args[0]+"-failure")
    for filename in ("history.html","contact.html","reports-analytics.html","mafia-club.html","tech-training.html","technician-mobile-app.html","communication-crm.html","work-grid.html"):
        page(filename)
    assert not errors,errors
finally:
    if prefix:
        call("DELETE","")
