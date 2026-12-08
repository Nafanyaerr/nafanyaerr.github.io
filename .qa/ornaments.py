import json
import sys
from selenium import webdriver
from selenium.webdriver import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

name = sys.argv[1]
if name == 'safari':
    browser = webdriver.Safari()
elif name == 'chrome':
    opts = webdriver.ChromeOptions()
    browser = webdriver.Chrome(options=opts)
else:
    opts = webdriver.FirefoxOptions()
    browser = webdriver.Firefox(options=opts)

try:
    print(name, browser.capabilities.get('browserVersion'), browser.capabilities.get('platformName'))
    browser.set_window_size(1440, 960)
    wait = WebDriverWait(browser, 30)
    browser.get('https://afonina.uk/#selected-work')
    print('Home', browser.title, browser.current_url, browser.execute_script("return [innerWidth,matchMedia('(hover:hover) and (pointer:fine)').matches]"))
    wait.until(lambda b: len(b.find_elements(By.CSS_SELECTOR, '.project-pattern [data-cross]')) > 0)
    cards = browser.find_elements(By.CSS_SELECTOR, '.project')
    assert len(cards) == 6
    for card in cards:
        print('Checking', card.get_attribute('class'))
        target = card.find_element(By.CSS_SELECTOR,'.project-image')
        hit = browser.execute_async_script("""
          const el=arguments[0],done=arguments[arguments.length-1];
          el.scrollIntoView({block:'center',behavior:'instant'});
          requestAnimationFrame(()=>requestAnimationFrame(()=>{
            const r=el.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2;
            const actual=document.elementFromPoint(x,y);
            done([actual?.closest('.project')===el.closest('.project'),x,y,actual?.tagName]);
          }));""",target)
        print('Mouse target',hit)
        assert hit[0], hit
        ActionChains(browser).move_to_element(target).perform()
        wait.until(lambda b: len(card.find_elements(By.CSS_SELECTOR,'.project-pattern [data-cross].is-visible')) > 0)
        intersects = browser.execute_script("""
          const card=arguments[0], boxes=[...card.querySelectorAll('.project-image')].map(el=>el.getBoundingClientRect());
          const m=card.querySelector('.project-pattern svg').getScreenCTM();
          return [...card.querySelectorAll('.project-pattern [data-cross]')].filter(el=>{
            const x=el.x.baseVal.value,y=el.y.baseVal.value;
            const start=new DOMPoint(x,y).matrixTransform(m);
            const end=new DOMPoint(x+el.width.baseVal.value,y+el.height.baseVal.value).matrixTransform(m);
            return boxes.some(b=>Math.min(end.x,b.right)-Math.max(start.x,b.left)>.3 && Math.min(end.y,b.bottom)-Math.max(start.y,b.top)>.3);
          }).length;""", card)
        assert intersects == 0, (card.text, intersects)
    print('All six project hovers protect their own screenshots.')
    browser.get('https://afonina.uk/about.html#about-making')
    wait.until(lambda b:b.find_elements(By.ID, 'about-making'))
    for width in [1440, 900, 700]:
        browser.set_window_size(width, 860)
        metrics = browser.execute_async_script("""
          const done=arguments[arguments.length-1];
          (async()=>{
            await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
            const box=document.querySelector('#about-making'),rect=el=>el.getBoundingClientRect();
            const motifs=await Promise.all(['flower-left','flower-right','middle','lower','dinosaur'].map(async id=>{
              const img=box.querySelector('[src$="cyan-'+id+'.svg"]'),svg=await(await fetch(img.src)).text();
              const size=svg.match(/viewBox="0 0 (\\d+) (\\d+)"/);
              const r=rect(img),sx=r.width/Number(size[1]),sy=r.height/Number(size[2]);
              const pts=Array.from(svg.matchAll(/M([\\d.]+) ([\\d.]+) /g),m=>[r.x+(Number(m[1])-.5)*sx,r.y+(Number(m[2])+.5)*sy]);
              if(!pts.length)throw Error('no visible stitch data');return {r,sx,pts};
            }));
            let clear=Infinity;
            for(const [i,a] of motifs.entries())for(const b of motifs.slice(i+1))for(const[x,y]of a.pts)for(const[xx,yy]of b.pts)clear=Math.min(clear,Math.max(Math.abs(x-xx),Math.abs(y-yy))/a.sx-1);
            done({clear,foot:Math.abs(motifs[4].r.bottom-rect(box.querySelector('.about-photo--fossil')).top),overflow:document.documentElement.scrollWidth-document.documentElement.clientWidth});
          })().catch(e=>done({error:String(e)}));""")
        print(width, json.dumps(metrics))
        assert not metrics.get('error') and metrics['clear'] > .96 and metrics['foot'] < .1 and metrics['overflow'] <= 1, metrics
    link=browser.find_element(By.CSS_SELECTOR,'#about-making a[href$="578-11133.webp"]')
    browser.execute_script("arguments[0].scrollIntoView({block:'center',behavior:'instant'})",link)
    link.click()
    wait.until(lambda b:b.find_element(By.CSS_SELECTOR,'.case-lightbox[open] .case-lightbox-image').get_property('naturalWidth') > 0)
    browser.find_element(By.CSS_SELECTOR,'.case-lightbox-close').click()
    wait.until(lambda b:not b.find_elements(By.CSS_SELECTOR,'.case-lightbox[open]'))
    print('About photos open and close, motifs are separated by a full stitch, feet meet the fossil photo.')
finally:
    browser.quit()
