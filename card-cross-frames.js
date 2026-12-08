import goat from './hero-goat-frames-v17.js';
import {stitchFramePath} from './stitch-frame-path.mjs';
import {readStitchGrid} from './stitch-grid.mjs';

// Repeat the approved goat stitch at its rendered size. Whole cells keep
// opposite edges symmetric without stretching any individual cross.
const NS='http://www.w3.org/2000/svg';
const cards=[...document.querySelectorAll('.home-frame501 .project, .case-card-cover .project')];
const hero=document.querySelector('.hero-goat');
const make=(tag,attrs={})=>{const el=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);return el};
function frame(host,columns,rows,cell,left,top){
  const key=`connected/${columns}/${rows}`;
  let svg=host.querySelector(':scope > .cover-frame');
  if(host.dataset.stitchFrame!==key){
    const next=make('svg',{class:'cover-frame',width:'100%',height:'100%',overflow:'visible',fill:goat.color,'aria-hidden':'true'});
    next.setAttribute('data-stitch-count',2*columns+2*rows-4);
    next.append(make('path',{'data-frame-contour':'',d:stitchFramePath(goat.glyph,columns,rows)}));
    svg.replaceWith(next);
    svg=next;
    host.dataset.stitchFrame=key;
  }
  svg.dataset.cell=cell;
  // Place the contour in CSS pixels, including fractional stitches, without
  // a second fitted viewBox or a separately rounded percentage transform.
  svg.firstElementChild.setAttribute('transform',`translate(${left} ${top}) scale(${cell})`);
}
function update(){
  // Case pages use the shared responsive goat stitch scale without rendering a hero.
  const grid=hero && readStitchGrid(hero);
  const cell=grid ? grid.pitch : parseFloat(getComputedStyle(cards[0]).fontSize);
  if(!cell)return;
  const snap4=value=>Math.round(value/4)*4;
  for(const card of cards){
    const css=getComputedStyle(card),cardBox=card.getBoundingClientRect();
    const available=cardBox.width-parseFloat(css.paddingLeft)-parseFloat(css.paddingRight);
    const visual=card.querySelector('.project-visual');
    const width=snap4(available),height=snap4(width*346.335846/527.625549);
    const columns=Math.max(4,Math.round(width/cell));
    const rows=Math.max(4,Math.round(height/cell));
    const phones=[...visual.querySelectorAll('.phone-window')];
    visual.style.setProperty('--frame-cell',`${cell}px`);
    visual.style.width=`${width}px`;visual.style.height=`${height}px`;
    const visualBox=visual.getBoundingClientRect();
    let frameX=visualBox.left+(visualBox.width-columns*cell)/2;
    let frameY=visualBox.top+(visualBox.height-rows*cell)/2;
    if(grid){
      frameX=grid.x+Math.round((frameX-grid.x)/cell)*cell;
      frameY=grid.y+Math.round((frameY-grid.y)/cell)*cell;
    }
    card.style.setProperty('--cover-left',`${frameX-cardBox.left-parseFloat(css.paddingLeft)}px`);
    card.style.setProperty('--cover-right',`${cardBox.right-parseFloat(css.paddingRight)-frameX-columns*cell}px`);
    card.style.setProperty('--cover-bottom-offset',`${frameY+rows*cell-visualBox.bottom}px`);
    const fit=(host,startColumn,span)=>{
      const box=host.getBoundingClientRect();
      const left=frameX+startColumn*cell-box.left,top=frameY-box.top;
      host.style.setProperty('--frame-inset',`${top+cell}px ${box.width-span*cell-left+cell}px ${box.height-rows*cell-top+cell}px ${left+cell}px`);
      frame(host,span,rows,cell,left,top);
    };
    if(phones.length){
      // Choose the gap (1–3 stitches) that leaves three identical whole-stitch frames.
      const gap=3-(columns%3);
      const span=(columns-2*gap)/3;
      visual.style.gap=`${gap*cell}px`;
      for(const phone of phones){
        phone.style.width=`${span*cell}px`;
        phone.style.height=`${height}px`;
      }
      phones.forEach((phone,i)=>fit(phone,i*(span+gap),span));
    }else{
      fit(visual,0,columns);
    }
  }
  document.dispatchEvent(new Event('project-frames-layout'));
}
if(cards.length){
  // An earlier row or the hero can move a frame without changing its size.
  const observer=new ResizeObserver(()=>requestAnimationFrame(update));
  for(const el of [...cards,hero,hero?.closest('.hero'),document.querySelector('.figma-work')]){
    if(el)observer.observe(el);
  }
  window.addEventListener('resize',update,{passive:true});
  update();
  document.fonts.ready.then(update);
}
