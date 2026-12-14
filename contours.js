"use strict";
window.ReelContours=(()=>{
function segments(v,t){
  const p=[[0,0],[1,0],[1,1],[0,1]],hits=[];
  for(let k=0;k<4;k++){
    let q=(k+1)%4;
    if((v[k]<t)!==(v[q]<t)){
      let f=(t-v[k])/(v[q]-v[k]);
      hits.push([p[k][0]+f*(p[q][0]-p[k][0]),p[k][1]+f*(p[q][1]-p[k][1])]);
    }
  }
  if(hits.length===2)return [hits];
  if(hits.length===4){
    const center=(v[0]+v[1]+v[2]+v[3])/4;
    return (center<t)===(v[0]<t)?[[hits[0],hits[1]],[hits[2],hits[3]]]:[[hits[0],hits[3]],[hits[1],hits[2]]];
  }
  return [];
}
function pxDist(a,b){return Math.hypot(a.x-b.x,a.y-b.y)}
function fixedPriority(t){
  const majors=[20,50,100,180,200,250,400,500,600,1000,2000,3000,4000];
  if(majors.includes(t))return 4;
  if(t%500===0)return 3;
  if(t%100===0)return 2;
  if(t%50===0)return 1;
  return 0;
}
function maxLabelsForZoom(z){return z<9?2:z<11?3:z<13?4:5}
function computeLabelPlan(depths,metrics){
  if(!depths.length)return [];
  const levels=depths.slice().sort((a,b)=>a-b).map((t,i,arr)=>{
    const prev=i?arr[i-1]:null,next=i<arr.length-1?arr[i+1]:null;
    const gap=Math.min(prev===null?Infinity:t-prev,next===null?Infinity:next-t);
    const m=metrics.get(t)||{len:0};
    const score=(Number.isFinite(gap)?gap:0)*10 + Math.min(240,m.len/6) + fixedPriority(t)*180;
    return {t,gap,score,len:m.len||0};
  }).filter(x=>x.len>40);
  return levels.sort((a,b)=>b.score-a.score).map(x=>x.t);
}
function chooseAngle(){ return -90; } // readable south-to-north
function initDensity(){
  const interval=document.getElementById('interval');
  if(!interval||document.getElementById('adaptiveDensity'))return;
  const row=document.createElement('label'); row.id='adaptiveDensityRow';
  row.style.flexWrap='wrap';
  const title=document.createElement('span');title.textContent='Highlighted contours';
  const slider=document.createElement('input');slider.type='range';slider.id='adaptiveDensity';slider.min='1';slider.max='20';slider.step='1';slider.value='3';slider.setAttribute('aria-label','Maximum highlighted and numbered contours');
  try{const n=Number(localStorage.getItem('reel-adaptive-density'));if(Number.isInteger(n)&&n>=1&&n<=20)slider.value=String(n)}catch{}
  const output=document.createElement('output');output.id='adaptiveDensityValue';output.htmlFor='adaptiveDensity';output.textContent=slider.value+' max';
  const hint=document.createElement('small');hint.textContent='Fewer labels ← → More labels';hint.style.cssText='flex-basis:100%;opacity:.8';
  row.append(title,slider,output,hint);interval.closest('label').after(row);
  const sync=()=>{const enabled=interval.value==='auto';row.style.display=enabled?'flex':'none';slider.disabled=!enabled;};
  interval.addEventListener('change',sync);sync();let timer;
  slider.addEventListener('input',()=>{output.textContent=slider.value+' max';try{localStorage.setItem('reel-adaptive-density',slider.value)}catch{}clearTimeout(timer);timer=setTimeout(()=>window.ReelTerrain?.draw(),100)});
}
initDensity();
function draw(g,map,group,choice){
  group.clearLayers();
  const b=map.getBounds(),z=map.getZoom(),size=map.getSize();
  const step=Math.max(1,Math.ceil(Math.max((b.getEast()-b.getWest())/g.dx,(b.getNorth()-b.getSouth())/g.dy)/650));
  const x0=Math.max(0,Math.floor((b.getWest()-g.west)/g.dx)-step),x1=Math.min(g.w-1,Math.ceil((b.getEast()-g.west)/g.dx)+step),y0=Math.max(0,Math.floor((g.north-b.getNorth())/g.dy)-step),y1=Math.min(g.h-1,Math.ceil((g.north-b.getSouth())/g.dy)+step);
  const groups=new Map(), metrics=new Map(), candidates=new Map();
  let renderer=L.canvas({pane:'depthLines',padding:.15});
  const ok=v=>Number.isFinite(v)&&v>0;
  const interval=z<7?1000:z<9?200:z<11?100:z<13?40:20;

  for(let y=y0;y+step<=y1;y+=step)for(let x=x0;x+step<=x1;x+=step){
    let a=y*g.w+x,v=[g.values[a],g.values[a+step],g.values[a+step*(g.w+1)],g.values[a+step*g.w]];
    if(!v.every(ok))continue;
    let lo=Math.min(...v),hi=Math.max(...v),d=choice==='auto'?interval:Number(choice);
    if(!Number.isFinite(d)||d<=0)continue;
    for(let t=Math.ceil(lo/d)*d;t<hi;t+=d){
      if(t<=0)continue;
      for(let seg of segments(v,t)){
        let ll=seg.map(p=>[g.north-(y+p[1]*step)*g.dy,g.west+(x+p[0]*step)*g.dx]);
        if(!groups.has(t))groups.set(t,[]);
        groups.get(t).push(ll);
        const p0=map.latLngToContainerPoint(ll[0]), p1=map.latLngToContainerPoint(ll[1]);
        const len=pxDist(p0,p1);
        metrics.set(t,{len:(metrics.get(t)?.len||0)+len});
        if(len>0.01){
          const cx=(p0.x+p1.x)/2, cy=(p0.y+p1.y)/2;
          if(cx>22&&cy>38&&cx<size.x-22&&cy<size.y-38){
            if(!candidates.has(t))candidates.set(t,new Map());
            const bucket=Math.floor(cx/24)+','+Math.floor(cy/32), pool=candidates.get(t);
            const angleScore=Math.abs(p1.y-p0.y)/len;
            const candidate={ll:[(ll[0][0]+ll[1][0])/2,(ll[0][1]+ll[1][1])/2],len,x:cx,y:cy,score:angleScore*10+Math.min(len,20)};
            if(!pool.has(bucket)||pool.get(bucket).score<candidate.score)pool.set(bucket,candidate);
          }
        }
      }
    }
  }

  const ranked=computeLabelPlan([...groups.keys()].filter(t=>candidates.has(t)),metrics);
  const requested=Number(document.getElementById('adaptiveDensity')?.value||3);
  const limit=choice==='auto'?Math.max(1,Math.min(20,Math.round(requested)||3)):maxLabelsForZoom(z);
  const sstOn=(document.getElementById('oceanLayer')?.value||'sst')==='sst'&&!!document.getElementById('sstVisible')?.checked || !['sst','topo','none'].includes(document.getElementById('oceanLayer')?.value||'sst');
  const boxes=[],placed=new Map();
  for(const t of ranked){
    if(placed.size>=limit)break;
    const list=[...candidates.get(t).values()].sort((a,b)=>b.score-a.score);
    const text=`${t}m`,w=20,h=Math.max(34,text.length*7+6),pad=10;
    for(const c of list){
      const box={x1:c.x-w/2-pad,y1:c.y-h/2-pad,x2:c.x+w/2+pad,y2:c.y+h/2+pad};
      if(box.x1<0||box.y1<0||box.x2>size.x||box.y2>size.y)continue;
      if(boxes.some(b=>!(box.x2<b.x1||box.x1>b.x2||box.y2<b.y1||box.y1>b.y2)))continue;
      boxes.push(box);placed.set(t,{c,text,w,h});break;
    }
  }
  for(const [t,lines] of groups){
    const major=placed.has(t);
    const color=!sstOn&&t<200?(major?'#16394f':'#456879'):(major?'#f3fbff':'#8fb0c2');
    L.polyline(lines,{pane:'depthLines',renderer,color,weight:major?2.0:0.75,opacity:major?.92:.32,interactive:false,smoothFactor:0}).addTo(group);
  }
  for(const {c,text,w,h} of placed.values()){
    const html=`<div class="depth-label-chip" style="position:absolute;left:50%;top:50%;transform:translate(-50%,-50%) rotate(${chooseAngle()}deg);background:none;border:0;padding:0;white-space:nowrap;">${text}</div>`;
    L.marker(c.ll,{pane:'depthLabels',interactive:false,icon:L.divIcon({className:'depth-label-wrap',html,iconSize:[w,h],iconAnchor:[w/2,h/2]})}).addTo(group);
  }
  const output=document.getElementById('adaptiveDensityValue');if(output&&choice==='auto')output.textContent=`${placed.size}/${limit}`;
}
return {draw,segments};})();
