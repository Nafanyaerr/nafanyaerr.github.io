import { makeHoverField } from './figma-hover-layout.mjs';
import { createStitchReveal } from './stitch-reveal.mjs';
import goat from './hero-goat-frames-v17.js';
import { readStitchGrid } from './stitch-grid.mjs';
// Original layouts use 8.25px stitches. The paired homepage follows the
// rendered goat cell size; responsive layouts repeat the native motifs.
const CELL = 8.25;
const REVEAL_MS = 440;
const NS = 'http://www.w3.org/2000/svg';
const goatStage = document.querySelector('.hero-goat');
const cards = [...document.querySelectorAll('.project')];
const states = new WeakMap();
let motifs;
function element(tag, attrs = {}) {
  const node = document.createElementNS(NS, tag);
  for (const [key,value] of Object.entries(attrs)) node.setAttribute(key,value);
  return node;
}
function addCross(parent,name,x,y,cell=CELL) {
  const node=element('use',{href:`#card-cross-${name}`,x,y,width:cell,height:cell,'data-cross':''});
  parent.append(node);
  return node;
}
function reveal(card,origin) {
  const state=states.get(card);
  if(!state?.pixels?.length) return;
  card.classList.add('pattern-revealing');
  state.revealer.start(state.pixels,origin,{duration:REVEAL_MS,cellSize:state.cellSize||CELL,instant:reducedMotion.matches});
}
function hide(card) {
  const state=states.get(card);
  state?.revealer.reset();
  card.classList.remove('pattern-revealing');
}
function leave(card) {
  states.get(card).pointerOrigin=null;
  if(!card.matches(':focus-visible')) hide(card);
}
function enter(card,event) {
  if(!hover.matches||event.pointerType==='touch') return;
  const state=states.get(card),rect=card.getBoundingClientRect();
  state.pointerOrigin={x:event.clientX-rect.left,y:event.clientY-rect.top};
  reveal(card,state.pointerOrigin);
}
function replacePattern(layer,svg) {
  layer.replaceChildren(...(svg ? [svg] : []));
  document.dispatchEvent(new Event('project-pattern-layout'));
}
// Protect this card's crops throughout their hover/focus zoom. Its ornament
// can extend across the frames and screenshots of adjacent cards.
function measureScreens(card) {
  const bounds=[];
  for(const image of card.querySelectorAll('.project-image')) {
    const box=image.getBoundingClientRect(),style=getComputedStyle(image);
    const scale=style.transform==='none'?1:new DOMMatrixReadOnly(style.transform).a;
    const zoom=Number(style.getPropertyValue('--cover-zoom'))||1;
    const cx=(box.left+box.right)/2,cy=(box.top+box.bottom)/2;
    const edge=(value,center,choose)=>{
      const offset=(value-center)/scale;
      return center+choose(offset,offset*zoom);
    };
    // In the alternative grid the pair zooms together. Leave its gutter open.
    const screens=image.matches('.mobile-screen-pair')?image.querySelectorAll('img'):[image];
    for(const screen of screens) {
      const r=screen===image?box:screen.getBoundingClientRect();
      bounds.push({left:edge(r.left,cx,Math.min),right:edge(r.right,cx,Math.max),
        top:edge(r.top,cy,Math.min),bottom:edge(r.bottom,cy,Math.max)});
    }
  }
  for(const frame of card.querySelectorAll('.cover-frame')) {
    // An SVG viewport is not necessarily the size of its snapped stitch border.
    bounds.push((frame.querySelector('[data-frame-contour]')||frame).getBoundingClientRect());
  }
  return bounds;
}
function drawAll() {
  if(!motifs) return;
  for(const card of cards) draw(card);
}
function draw(card) {
  const state=states.get(card);
  if(!state) return;
  const rect=card.getBoundingClientRect(), width=rect.width, height=rect.height;
  const grid=goatStage && readStitchGrid(goatStage);
  const CELL=grid?.pitch||8.25;
  // Use the fabric intersection nearest the card as its local (0,0).
  // Subtract this origin before clipping motifs against the screen and caption.
  const gridLeft=grid ? grid.x+Math.round((rect.left-grid.x)/CELL)*CELL : rect.left;
  const gridTop=grid ? grid.y+Math.round((rect.top-grid.y)/CELL)*CELL : rect.top;
  const shiftX=gridLeft-rect.left,shiftY=gridTop-rect.top;
  const localBox=box=>({left:(box.left-gridLeft)/CELL,top:(box.top-gridTop)/CELL,
    right:(box.right-gridLeft)/CELL,bottom:(box.bottom-gridTop)/CELL});
  const visual=localBox(card.querySelector('.project-visual').getBoundingClientRect());
  const copy=localBox(card.querySelector('.project-copy').getBoundingClientRect());
  const drawable=hover.matches||card.matches(':focus-visible');
  const mediaBoxes=drawable?measureScreens(card).map(localBox):[];
  const signature=[CELL,width,height,gridLeft,shiftX,shiftY,document.documentElement.clientWidth,drawable,...Object.values(visual),...Object.values(copy),...mediaBoxes.flatMap(box=>Object.values(box))].join('/');
  if(signature===state.signature) return;
  state.signature=signature;
  // Cancel the previous clock before replacing any SVG nodes on resize.
  hide(card);
  if(!drawable) {
    replacePattern(state.layer);
    state.pixels=[];
    return;
  }
  const motif=motifs[state.name];
  const leftRoom=Math.max(0,Math.floor(gridLeft/CELL)-2);
  const rightRoom=Math.max(0,Math.floor((document.documentElement.clientWidth-gridLeft-width)/CELL)-2);
  const pixels=makeHoverField(motif,{width:width/CELL,leftRoom,rightRoom,visual,copy,mediaBoxes})
    .map(([x,y])=>({x:shiftX+x*CELL,y:shiftY+y*CELL}));
  state.focusOrigin={x:shiftX+(visual.left+visual.right)*CELL/2,y:shiftY+(visual.top+visual.bottom)*CELL/2};
  const svg=element('svg',{width,height,viewBox:`0 0 ${width} ${height}`,fill:motif.colour,overflow:'visible','aria-hidden':'true'});
  const defs=element('defs'),symbol=element('symbol',{id:`card-cross-${state.name}`,viewBox:'0 0 1 1'});
  symbol.append(element('path',{d:goat.glyph}));defs.append(symbol);svg.append(defs);
  // Its bounds include every cross, even before the hover reveal starts.
  const footprint=element('g',{'data-pattern-footprint':''});
  state.cellSize=CELL;
  state.pixels=pixels.map(pixel=>({...pixel,node:addCross(footprint,state.name,pixel.x,pixel.y,CELL)}));
  svg.append(footprint);
  replacePattern(state.layer,svg);
  if(state.pointerOrigin) reveal(card,state.pointerOrigin);
  else if(card.matches(':focus-visible')) reveal(card,state.focusOrigin);
  return true;
}
const observer=new ResizeObserver(drawAll);
document.addEventListener('project-frames-layout',drawAll);
const hover=matchMedia('(hover:hover) and (pointer:fine)');
const reducedMotion=matchMedia('(prefers-reduced-motion:reduce)');
let loading;
function initialize() {
  if(loading) return;
  loading=fetch('assets/patterns/figma-hover.json').then(response=>{
    if(!response.ok) throw new Error('Pattern unavailable');
    return response.json();
  }).then(data=>{
    motifs=data;
    for(const card of cards) {
      const name=[...card.classList].find(value=>value.startsWith('project-')).slice(8);
      if(!motifs[name]) continue;
      const layer=document.createElement('div');
      layer.className='project-pattern';layer.setAttribute('aria-hidden','true');card.prepend(layer);
      card.classList.add('has-ornament');
      card.tabIndex=0;
      states.set(card,{name,layer,pointerOrigin:null,revealer:createStitchReveal()});observer.observe(card);
      card.addEventListener('pointerenter',event=>enter(card,event));
      // Also catch the first move if the pointer was already over the card
      // while its SVG assets were loading. Do not restart on every movement.
      card.addEventListener('pointermove',event=>{
        if(!states.get(card).pointerOrigin) enter(card,event);
      });
      card.addEventListener('pointerleave',()=>leave(card));
      card.addEventListener('pointercancel',()=>leave(card));
      card.addEventListener('focus',()=>{
        const rebuilt=draw(card);
        const state=states.get(card);
        if(!rebuilt&&card.matches(':focus-visible')&&!state.pointerOrigin) reveal(card,state.focusOrigin);
      });
      card.addEventListener('blur',()=>{
        if(!states.get(card).pointerOrigin) hide(card);
        draw(card);
      });
    }
    drawAll();
  }).catch(()=>{loading=null;});
}
hover.addEventListener('change',()=>{
  if(!hover.matches) for(const card of cards) {
    const state=states.get(card);
    if(state) state.pointerOrigin=null;
  }
  drawAll();
});
window.addEventListener('resize',drawAll,{passive:true});
reducedMotion.addEventListener('change',()=>{
  drawAll();
  if(reducedMotion.matches) for(const card of cards) {
    if(card.classList.contains('pattern-revealing')) states.get(card)?.revealer.finish();
  }
});
initialize();
