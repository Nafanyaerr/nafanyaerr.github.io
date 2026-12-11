const assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const fs=require('node:fs');
const {setTimeout:delay}=require('node:timers/promises');
const report={checks:[]};
async function until(fn,detail,ms=45000){
 const finish=Date.now()+ms;let last;while(Date.now()<finish){try{const v=await fn();if(v)return v;}catch(e){last=e.message}await delay(500)}throw Error(detail+' timed out: '+(last||'no match'));
}
(async()=>{
 const target=await until(async()=>{const targets=await fetch('http://127.0.0.1:9222/json/list').then(r=>r.json());return targets.find(t=>t.type==='page'&&t.url.startsWith('https://afonina.uk'))||targets.find(t=>t.type==='page')},'Chrome DevTools tab');
 const socket=new WebSocket(target.webSocketDebuggerUrl);await new Promise((resolve,reject)=>{socket.onopen=resolve;socket.onerror=reject});
 let seq=0;const waiting=new Map();socket.onmessage=e=>{const m=JSON.parse(e.data);if(!waiting.has(m.id))return;const {ok,bad}=waiting.get(m.id);waiting.delete(m.id);m.error?bad(Error(JSON.stringify(m.error))):ok(m.result)};
 function cdp(method,params={}){return new Promise((ok,bad)=>{const id=++seq;waiting.set(id,{ok,bad});socket.send(JSON.stringify({id,method,params}))})}
 async function ev(expression){const r=await cdp('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||'JS error');return r.result.value}
 async function navigate(path,s){await cdp('Page.navigate',{url:'https://afonina.uk/'+path});await until(()=>ev('!!document.querySelector('+JSON.stringify(s)+') && document.readyState==="complete"'),'Ready '+path);await delay(350)}
 async function point(selector){return ev('('+((q)=>{const el=document.querySelector(q);el.scrollIntoView({block:'center',behavior:'instant'});const r=el.getBoundingClientRect();const x=r.left+r.width*.52,y=r.top+r.height*.52;return {x,y,hit:el.contains(document.elementFromPoint(x,y)),width:r.width,height:r.height}}).toString()+')('+JSON.stringify(selector)+')')}
 async function tap(s){const a=await point(s);assert.ok(a.hit,s+' unobscured '+JSON.stringify(a));await cdp('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:a.x,y:a.y}]});await delay(90);await cdp('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]})}
 async function webp(selector) {
  await ev('document.querySelector('+JSON.stringify(selector)+').scrollIntoView({block:"center",behavior:"instant"})');
  const info=await until(()=>ev('('+((sel)=>{
   const el=document.querySelector(sel);
   if(!el.complete || !el.naturalWidth || !el.currentSrc) return null;
   return {src:el.currentSrc,width:el.naturalWidth,height:el.naturalHeight};
  }).toString()+')('+JSON.stringify(selector)+')'),'WebP decode '+selector);
  assert.ok(info.src.startsWith('https://afonina.uk/') && info.src.endsWith('.webp'),JSON.stringify(info));
  const header=await fetch(info.src,{method:'HEAD'});assert.equal(header.status,200);assert.equal(header.headers.get('content-type')?.split(';')[0],'image/webp');
  return info;
 }
 await cdp('Page.enable');await navigate('','#selected-work .project-mobile');
 report.browser=await cdp('Browser.getVersion');
 report.android=execFileSync('adb',['shell','getprop','ro.build.version.release'],{encoding:'utf8'}).trim();
 report.capabilities=await ev('({hover:matchMedia("(hover: hover)").matches,coarse:matchMedia("(pointer: coarse)").matches,maxTouchPoints:navigator.maxTouchPoints,width:innerWidth,cards:document.querySelectorAll("#selected-work .project").length})');
 assert.equal(report.capabilities.hover,false);assert.equal(report.capabilities.coarse,true);assert.ok(report.capabilities.maxTouchPoints>0);assert.equal(report.capabilities.cards,6);
 const cover=await webp('#selected-work img[src$="callgrid-cover.webp"]');
 assert.match(cover.src,/callgrid-cover-\d+w\.webp$/);report.checks.push(['Responsive WebP on Home',cover]);
 await tap('.project-mobile .project-copy h3');
 await until(()=>ev('location.pathname==="/technician-mobile-app.html" && document.readyState==="complete"'),'Project after one tap');report.checks.push('No hover; one tap opened the Field Service App case');
 await navigate('about.html#about-making','#about-making');
 async function geometry(){return ev('('+(()=>{
 const c=document.querySelector('#about-making'),box=s=>c.querySelector(s).getBoundingClientRect();const d=box('[src$="cyan-dinosaur.svg"]'),y=box('a[href$="578-11133.webp"] img'),f=box('.about-photo--fossil');return {viewport:innerWidth,overflow:document.documentElement.scrollWidth-innerWidth,footGap:d.bottom-f.top,headCells:(d.right-y.right)/(d.width/36),rotation:screen.orientation.type}}).toString()+')()')}
 async function geom(label){const g=await geometry();assert.ok(Math.abs(g.footGap)<.1,JSON.stringify(g));assert.ok(Math.abs(g.headCells-10)<.06,JSON.stringify(g));assert.ok(Math.abs(g.overflow)<=1,JSON.stringify(g));report.checks.push([label,g]);return g}
 const portrait=await geom('Portrait');
 async function openPortrait(label, fullSizeAlreadyCached=false) {
  const link='#about-making a[href$="578-11133.webp"]';
  const thumb=await webp(link+' img');
  assert.match(thumb.src,fullSizeAlreadyCached ? /578-11133(?:-\d+w)?\.webp$/ : /578-11133-\d+w\.webp$/);
  await tap(link);
  await until(()=>ev('!!document.querySelector("#case-image-viewer[open] .case-lightbox-image")'),'Photo opened by one tap');
  const full=await webp('#case-image-viewer[open] .case-lightbox-image');
  assert.equal(full.src,'https://afonina.uk/assets/about/578-11133.webp');
  assert.equal(full.width,960);assert.equal(full.height,1280);
  report.checks.push([label,{thumbnail:thumb,full}]);
  await ev('document.querySelector("#case-image-viewer[open]").close()');
 }
 await openPortrait('One tap in portrait');
 execFileSync('adb',['shell','settings','put','system','accelerometer_rotation','0']);execFileSync('adb',['shell','settings','put','system','user_rotation','1']);
 await until(async()=>{const g=await geometry();return g.viewport>portrait.viewport},'Rotate emulator');await delay(400);await geom('Landscape');await openPortrait('One tap in landscape',true);socket.close();
 console.log(JSON.stringify(report,null,2));if(process.env.GITHUB_STEP_SUMMARY)fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY,'## Android Chrome\n\n```json\n'+JSON.stringify(report,null,2)+'\n```\n');
})().catch(e=>{console.error(JSON.stringify(report,null,2),e);process.exit(1)});
