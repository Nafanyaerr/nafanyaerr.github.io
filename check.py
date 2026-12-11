import json
import platform
import os
from pathlib import Path
from urllib.parse import urlsplit

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

origin = 'https://afonina.uk'
out = Path('evidence')
out.mkdir(exist_ok=True)
name = os.environ.get('QA_BROWSER', 'safari')
driver = {'safari':webdriver.Safari,'chrome':webdriver.Chrome,'firefox':webdriver.Firefox}[name]()
report = {
    'system': platform.system() + ' ' + (platform.mac_ver()[0] or platform.release()),
    'browser': driver.capabilities['browserName'],
    'version': driver.capabilities['browserVersion'],
    'checks': [],
}
print('Native browser:', report, flush=True)
wait = WebDriverWait(driver, 18)
driver.set_script_timeout(20)

def decode(img):
    info = driver.execute_async_script("""
        const im=arguments[0], done=arguments[arguments.length-1];
        im.decode().then(async()=>{
          const u = im.currentSrc;
          const r = await fetch(u);
          done({src: new URL(u).pathname, width:im.naturalWidth, height:im.naturalHeight,
                status:r.status, mime:r.headers.get('content-type')});
        }).catch(e=>done({error:String(e)}));
    """, img)
    assert info.get('status') == 200 and info.get('mime','').split(';')[0]=='image/webp', info
    assert info['width']>0 and info['height']>0 and info['src'].endswith('.webp'), info
    return info

def check(route, selector, full=None):
    driver.get(origin + route)
    assert urlsplit(driver.current_url).hostname=='afonina.uk'
    img=wait.until(lambda d: d.find_element(By.CSS_SELECTOR, selector))
    driver.execute_script("arguments[0].scrollIntoView({block:'center',behavior:'instant'})", img)
    preview=decode(img)
    result={'route':route, 'preview':preview}
    report['checks'].append(result)
    if full:
        actual=img.find_element(By.XPATH,'..')
        target=actual.get_attribute('href')
        img.click()
        zoom=wait.until(lambda d: d.find_element(By.CSS_SELECTOR, 'dialog[open] .case-lightbox-image'))
        wait.until(lambda d: bool(zoom.get_attribute('src')))
        large=decode(zoom)
        assert large['src']==urlsplit(target).path, (large,target)
        assert [large['width'],large['height']]==full, large
        assert preview['src']!=large['src'], [preview,large]
        result['opened']=large
        driver.save_screenshot(str(out/(route.strip('/').split('.')[0]+'-open.png')))
        driver.find_element(By.CSS_SELECTOR,'dialog[open] .case-lightbox-close').click()
        wait.until(lambda d: not d.find_elements(By.CSS_SELECTOR,'dialog[open]'))
        result['closed']=True
    print('PASS',json.dumps(result),flush=True)

try:
    driver.set_window_size(1440, 960)
    check('/', 'img[src*="home-frame501/callgrid-cover"]')
    check('/about.html', 'a[href$="/bird-sketchbook.webp"] img', [1445,1088])
    check('/business-phone.html', 'a[href$="/callgrid-cover.webp"] img', [3024,1964])
except Exception:
    driver.save_screenshot(str(out / 'failure.png'))
    raise
finally:
    (out / 'results.json').write_text(json.dumps(report,indent=2))
    driver.quit()
