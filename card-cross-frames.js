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
    const rows=Math.max(4,Math.round(height/cell));
    const phones=[...visual.querySelectorAll('.phone-window')];
    const phoneGutter=parseFloat(css.getPropertyValue('--phone-gutter'));
    const compact=Number.isFinite(phoneGutter);
    visual.style.setProperty('--frame-cell',`${cell}px`);
    visual.style.width=`${width}px`;visual.style.height=`${height}px`;
    const fit=(host,hostWidth,round=Math.round)=>{
      const columns=Math.max(4,round(hostWidth/cell));
      const box=host.getBoundingClientRect();
      const frameWidth=columns*cell,frameHeight=rows*cell;
      let left=(box.width-frameWidth)/2,top=(box.height-frameHeight)/2;
      if(grid){
        // Shift the centered frame and its screenshot together, by at most half a stitch.
        left=grid.x+Math.round((box.left+left-grid.x)/cell)*cell-box.left;
        top=grid.y+Math.round((box.top+top-grid.y)/cell)*cell-box.top;
      }
      host.style.setProperty('--frame-inset',`${top+cell}px ${box.width-frameWidth-left+cell}px ${box.height-frameHeight-top+cell}px ${left+cell}px`);
      if(compact && host===(phones[0]??visual)){
        // Align the mobile caption with the painted border, including the first phone.
        card.style.setProperty('--cover-left',`${box.left+left-cardBox.left}px`);
        card.style.setProperty('--cover-bottom-offset',`${box.top+top+frameHeight-visual.getBoundingClientRect().bottom}px`);
      }
      frame(host,columns,rows,cell,left,top);
    };
    if(phones.length){
      let phoneWidth, gap;
      if(compact){
        // Whole stitch columns keep both visible gutters equal after snapping.
        gap=Math.max(1,Math.round(phoneGutter/cell))*cell;
        phoneWidth=Math.floor((width-2*gap)/(3*cell))*cell;
      }else{
        const minGap=Math.ceil(2*cell/4)*4;
        phoneWidth=Math.max(32,Math.floor((width-2*minGap)/3/8)*8);
        gap=(width-3*phoneWidth)/2;
      }
      visual.style.gap=`${gap}px`;
      for(const phone of phones){phone.style.width=`${phoneWidth}px`;phone.style.height=`${height}px`;}
      for(const phone of phones)fit(phone,phoneWidth,compact?Math.round:Math.ceil);
    }else{
      fit(visual,width);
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
