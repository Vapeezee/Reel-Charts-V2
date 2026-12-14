'use strict';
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
function upright(angle){while(angle>90)angle-=180;while(angle<-90)angle+=180;return angle}
function fixedPriority(t){
  const majors=[20,50,100,200,500,1000,2000,3000,4000];
  if(majors.includes(t))return 3;
  if(t%100===0)return 2;
  if(t%50===0)return 1;
  return 0;
}
function computeLabelPlan(depths,metrics){
  if(!depths.length)return new Set();
  const levels=depths.slice().sort((a,b)=>a-b).map((t,i,arr)=>{
    const prev=i?arr[i-1]:null,next=i<arr.length-1?arr[i+1]:null;
    const gap=Math.min(prev===null?Infinity:t-prev,next===null?Infinity:next-t);
    const m=metrics.get(t)||{len:0};
    const score=(Number.isFinite(gap)?gap:0)*8 + Math.min(220,m.len/7) + fixedPriority(t)*120;
    return {t,gap,score};
  });
  const target=Math.max(1,Math.min(6,Math.ceil(levels.length*0.10)));
  const chosen=new Set();
  for(const item of levels.sort((a,b)=>b.score-a.score)){
    if(chosen.size>=target)break;
    chosen.add(item.t);
  }
  return chosen;
}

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
    let lo=Math.min(...v),hi=Math.max(...v),d=choice==='auto'?interval:2*Number(choice);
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
        if(z>=6 && len>3){
          let mid=[(ll[0][0]+ll[1][0])/2,(ll[0][1]+ll[1][1])/2];
          let angle=Math.atan2(p1.y-p0.y,p1.x-p0.x)*180/Math.PI; if(angle<0)angle+=180;
          if(p0.x>24&&p0.y>24&&p0.x<size.x-24&&p0.y<size.y-24&&p1.x>24&&p1.y>24&&p1.x<size.x-24&&p1.y<size.y-24){
            if(!candidates.has(t))candidates.set(t,[]);
            candidates.get(t).push({ll:mid,angle,len,x:(p0.x+p1.x)/2,y:(p0.y+p1.y)/2});
          }
        }
      }
    }
  }

  const visibleDepths=[...groups.keys()].sort((a,b)=>a-b);
  const labelDepths=computeLabelPlan(visibleDepths,metrics);
  const sstOn=!!document.getElementById('sstVisible')?.checked;

  for(let [t,lines] of groups){
    let major=labelDepths.has(t);
    L.polyline(lines,{pane:'depthLines',renderer,color:!sstOn&&t<200?(major?'#143c58':'#37637b'):(major?'#eef7ff':'#a8c5d8'),weight:major?1.45:.65,opacity:major?.88:.42,interactive:false,smoothFactor:0}).addTo(group)
  }

  const labelBounds=[];
  function collides(x,y,w,h,pad=6){
    const box={x1:x-w/2-pad,y1:y-h/2-pad,x2:x+w/2+pad,y2:y+h/2+pad};
    return labelBounds.some(b=>!(box.x2<b.x1||box.x1>b.x2||box.y2<b.y1||box.y1>b.y2)) ? box : null;
  }

  if(z>=6){
    for(const t of labelDepths){
      const list=(candidates.get(t)||[]).sort((a,b)=>(b.len+12*Math.sin(b.angle*Math.PI/180))-(a.len+12*Math.sin(a.angle*Math.PI/180)));
      if(!list.length)continue;
      const repeats=1;
      let placed=0;
      for(const c of list){
        const text=`${t} m`, w=Math.max(34,text.length*7+10), h=18;
        const a=c.angle*Math.PI/180, rw=Math.abs(w*Math.cos(a))+Math.abs(h*Math.sin(a)), rh=Math.abs(w*Math.sin(a))+Math.abs(h*Math.cos(a));
        if(c.x-rw/2<16||c.y-rh/2<16||c.x+rw/2>size.x-16||c.y+rh/2>size.y-16)continue;
        if(collides(c.x,c.y,rw,rh,12))continue;
        labelBounds.push({x1:c.x-rw/2-12,y1:c.y-rh/2-12,x2:c.x+rw/2+12,y2:c.y+rh/2+12});
        const html=`<div class="depth-label-chip" style="position:absolute;left:50%;top:50%;background:transparent;border:0;padding:0;transform:translate(-50%,-50%) rotate(${c.angle.toFixed(1)}deg)">${text}</div>`;
        L.marker(c.ll,{pane:'depthLabels',interactive:false,icon:L.divIcon({className:'depth-label-wrap',html,iconSize:[w,h],iconAnchor:[w/2,h/2]})}).addTo(group);
        placed++;
        if(placed>=repeats)break;
      }
    }
  }
}
return {draw,segments};})();
