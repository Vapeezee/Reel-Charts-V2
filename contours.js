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
function computeLabelPlan(depths,metrics,z){
  if(!depths.length)return new Set();
  const levels=depths.slice().sort((a,b)=>a-b).map((t,i,arr)=>{
    const prev=i?arr[i-1]:null,next=i<arr.length-1?arr[i+1]:null;
    const gap=Math.min(prev===null?Infinity:t-prev,next===null?Infinity:next-t);
    const m=metrics.get(t)||{len:0};
    const score=(Number.isFinite(gap)?gap:0)*10 + Math.min(240,m.len/6) + fixedPriority(t)*180;
    return {t,gap,score,len:m.len||0};
  }).filter(x=>x.len>40);
  const target=maxLabelsForZoom(z);
  return new Set(levels.sort((a,b)=>b.score-a.score).slice(0,target).map(x=>x.t));
}
function chooseAngle(){ return -90; } // readable south-to-north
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
        if(z>=8 && len>36){
          const cx=(p0.x+p1.x)/2, cy=(p0.y+p1.y)/2;
          if(cx>28&&cy>28&&cx<size.x-28&&cy<size.y-28){
            if(!candidates.has(t))candidates.set(t,[]);
            candidates.get(t).push({ll:[(ll[0][0]+ll[1][0])/2,(ll[0][1]+ll[1][1])/2],len,x:cx,y:cy});
          }
        }
      }
    }
  }

  const visibleDepths=[...groups.keys()].sort((a,b)=>a-b);
  const labelDepths=computeLabelPlan(visibleDepths,metrics,z);
  const sstOn=!!document.getElementById('sstVisible')?.checked;

  for(let [t,lines] of groups){
    const major=labelDepths.has(t);
    const color=!sstOn&&t<200?(major?'#16394f':'#456879'):(major?'#f3fbff':'#8fb0c2');
    L.polyline(lines,{pane:'depthLines',renderer,color,weight:major?2.0:0.75,opacity:major?.92:.32,interactive:false,smoothFactor:0}).addTo(group)
  }

  const boxes=[];
  function overlaps(x,y,w,h,pad=10){
    const box={x1:x-w/2-pad,y1:y-h/2-pad,x2:x+w/2+pad,y2:y+h/2+pad};
    return boxes.some(b=>!(box.x2<b.x1||box.x1>b.x2||box.y2<b.y1||box.y1>b.y2))?box:null;
  }
  if(z>=8){
    for(const t of [...labelDepths].sort((a,b)=>a-b)){
      const list=(candidates.get(t)||[]).sort((a,b)=>b.len-a.len);
      if(!list.length)continue;
      const c=list[0];
      const text=`${t}m`, w=20, h=Math.max(34,text.length*7+6);
      const box=overlaps(c.x,c.y,w,h);
      if(box)continue;
      boxes.push(box||{x1:c.x-w/2,y1:c.y-h/2,x2:c.x+w/2,y2:c.y+h/2});
      const html=`<div class="depth-label-chip" style="transform:translate(-50%,-50%) rotate(${chooseAngle()}deg)">${text}</div>`;
      L.marker(c.ll,{pane:'depthLabels',interactive:false,icon:L.divIcon({className:'depth-label-wrap',html,iconSize:[w,h],iconAnchor:[w/2,h/2]})}).addTo(group);
    }
  }
}
return {draw,segments};})();
