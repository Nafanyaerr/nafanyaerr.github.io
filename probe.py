import base64
import json
import os
import sys
import time
import traceback
import urllib.error
import urllib.request
from pathlib import Path

URL = "https://afonina.uk/about.html#about-making"
PORT = "http://127.0.0.1:4723"
sid = ""
folder = Path("evidence")
target = "a[href$='578-11133.webp']"
close = ".case-lightbox-close"
key = "element-6066-11e4-a52e-4f735466cecf"

def api(method, route, data=None):
    req = urllib.request.Request(PORT + route, method=method, data=json.dumps(data).encode() if data is not None else None, headers={"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req, timeout=720) as r:
            value = json.load(r)["value"]
            if isinstance(value, dict) and "error" in value: raise RuntimeError(str(value)[:1600])
            return value
    except urllib.error.HTTPError as e: raise RuntimeError(str(e) + " " + e.read().decode()[:2000]) from e

def command(route, data=None, method="POST"):
    return api(method, "/session/" + sid + route, data)
def js(script, args=None): return command("/execute/sync", {"script":script,"args":args or []})
def element(css): return command("/element", {"using":"css selector", "value":css})[key]
def tap(el): return command("/element/" + el + "/click", {})
def wait_for(script, timeout=15):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        val = js(script)
        if val: return val
        time.sleep(.1)
    raise RuntimeError("Timed out: " + script)
def screenshot(name):
    (folder/name).write_bytes(base64.b64decode(command("/screenshot", method="GET")))

try:
    capabilities = {"platformName":"iOS","browserName":"Safari",
        "appium:automationName":"XCUITest","appium:udid":sys.argv[1],
        "appium:waitForIdleTimeout":0,"appium:animationCoolOffTimeout":0,
        "appium:usePreinstalledWDA":True,"appium:prebuiltWDAPath":os.environ["QA_WDA_PATH"],
        "appium:wdaLaunchTimeout":180000,"appium:wdaConnectionTimeout":180000,
        "appium:showXcodeLog":True,"appium:nativeWebTap":True,"appium:nativeWebTapStrict":True,
        "appium:safariInitialUrl":URL,"appium:webviewConnectRetries":80,
        "appium:settings[animationCoolOffTimeout]":0}
    sess = api("POST","/session",{"capabilities":{"alwaysMatch":capabilities,"firstMatch":[{}]}})
    sid = sess["sessionId"]
    print("DEVICE", json.dumps(sess["capabilities"]), flush=True)
    command("/timeouts",{"implicit":0,"pageLoad":60000,"script":10000})
    try:
        js("mobile: startAutomationSession")
        print("Using MobileSafari native WebKit Automation touch", flush=True)
    except RuntimeError as err:
        print("Using Appium's native touch path instead:",str(err)[:320], flush=True)
    command("/url", {"url":URL})
    wait_for("return document.querySelector('#about-making a[href$=\"578-11133.webp\"]') && !!document.querySelector('#case-image-viewer') && document.readyState !== 'loading'")
    js("return document.querySelector(\"#about-making a[href$='578-11133.webp']\").scrollIntoView({behavior:'instant',block:'center'})")
    photo = element(target)
    tap(photo)
    wait_for("return document.querySelector('dialog').open && document.querySelector('.case-lightbox-image').naturalWidth > 0")
    tap(element(close))
    wait_for("return !document.querySelector('dialog').open")
    js("""
      window.__qa = {events:[], geometry:null};
      const geo=()=>[innerWidth,innerHeight,visualViewport.width,visualViewport.height,scrollY];
      const rec=(type,e={})=>window.__qa.events.push({t:performance.now(),type,geom:geo(),
        pointer:e.pointerType || null, trusted:e.isTrusted ?? null, tag:e.target?.tagName || null,
        href:e.target?.closest?.('a')?.href || null, x:e.clientX ?? null, y:e.clientY ?? null});
      for (const type of ['pointerdown','pointerup','touchstart','touchend','click','orientationchange','resize']) window.addEventListener(type,e=>rec(type,e),{capture:true,passive:true});
      visualViewport.addEventListener('resize',e=>rec('visualresize',e));
      function frame() {
         if(visualViewport.width > visualViewport.height && innerWidth > 600 && !window.__qa.geometry){
           window.__qa.geometry = {t:performance.now(),geom:geo(),angle:window.orientation};
         }
         requestAnimationFrame(frame);
      }
      requestAnimationFrame(frame); rec('armed');
    """)
    print("Armed in portrait", js("return [innerWidth,innerHeight,screen.orientation?.angle,scrollY]"), flush=True)
    assert js("return innerWidth < innerHeight")
    command("/orientation",{"orientation":"LANDSCAPE"})
    until=time.monotonic()+5
    while not js("return window.__qa?.geometry != null") and time.monotonic() < until: pass
    # The touch is issued once. Zero scripted clicks or retries on the test image.
    tap(photo)
    report = wait_for("return window.__qa.events.some(e=>e.type==='click') && window.__qa", timeout=5)
    report["state"] = js("return {open:document.querySelector('dialog').open,src:document.querySelector('.case-lightbox-image').currentSrc,naturalWidth:document.querySelector('.case-lightbox-image').naturalWidth,caption:document.querySelector('.case-lightbox-caption').textContent,url:location.href,ua:navigator.userAgent}")
    (folder/"result.json").write_text(json.dumps(report,indent=2))
    screenshot("after-landscape-tap.png")
    print("RESULT", json.dumps(report), flush=True)
    counts={k: [e for e in report["events"] if e["type"]==k] for k in ["pointerdown","touchstart","click"]}
    assert all(len(v)==1 and v[0]["trusted"] for v in counts.values()),counts
    assert counts["pointerdown"][0]["pointer"]=="touch"
    assert all(v[0]["href"] and v[0]["href"].endswith("/578-11133.webp") for v in counts.values())
    state=report["state"]
    assert state["url"]==URL and state["open"] and state["src"].endswith("/578-11133.webp") and state["naturalWidth"]>0
    assert "holding balls of yarn" in state["caption"]
    print("First touch after landscape geometry (ms):",counts["pointerdown"][0]["t"]-report["geometry"]["t"])
except Exception:
    if sid:
        try: print("DIAGNOSTIC",js("return {url:location.href,title:document.title,events:window.__qa,dialog:document.querySelector('dialog')?.open}"),flush=True)
        except Exception: pass
        try: screenshot("diagnostic.png")
        except Exception: pass
    traceback.print_exc()
    sys.exit(1)
finally:
    if sid:
        try: api("DELETE","/session/"+sid)
        except Exception: pass
