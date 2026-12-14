"""Experimental contour-pattern translation, not a physical ocean forecast."""
import json, pathlib, datetime as dt
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from noon import ROOT, KEYS, write, ZONE, UTC

def edges(a):
    good=np.isfinite(a); z=gaussian_filter(np.nan_to_num(a),1); w=gaussian_filter(good.astype(float),1)
    z=np.divide(z,w,out=np.zeros_like(z),where=w>.99); gy,gx=np.gradient(z)
    return np.where(gaussian_filter(good.astype(float),2)>.99,np.hypot(gy,gx),np.nan)

def match(a,b,r=10):
    # Compare front patterns in overlapping valid water; positive shift moves older image down/right.
    a,b=edges(a),edges(b); h,w=a.shape; scores=[]
    for y in range(-r,r+1):
      for x in range(-r,r+1):
        aa=a[max(0,-y):min(h,h-y),max(0,-x):min(w,w-x)]
        bb=b[max(0,y):min(h,h+y),max(0,x):min(w,w+x)]
        ok=np.isfinite(aa)&np.isfinite(bb)
        if ok.sum()<max(50,.08*h*w):continue
        u,v=aa[ok],bb[ok]; u=u-u.mean();v=v-v.mean(); den=np.linalg.norm(u)*np.linalg.norm(v)
        if den>1e-8:scores.append((float(np.dot(u,v)/den),y,x))
    if not scores:return None
    score,y,x=max(scores); zero=next((s for s,yy,xx in scores if yy==xx==0),-1)
    if score<.35 or abs(y)==r or abs(x)==r:return None
    if score-zero<.015:y=x=0
    return y,x,score

def forecast(grids):
    if len(grids)<2:return []
    b=grids[-1]; a=grids[-2]
    if any(a[k]!=b[k] for k in KEYS):return []
    t=dt.datetime.fromisoformat(b['date']); old=dt.datetime.fromisoformat(a['date']); days=(t-old).total_seconds()/86400
    if not .9<=days<=1.1:return []
    shape=(b['h'],b['w']); A=np.array(a['values'],float).reshape(shape); B=np.array(b['values'],float).reshape(shape)
    # Subsample for inexpensive pattern matching, then translate at original grid spacing.
    stride=2 if max(shape)>200 else 1
    freshA=A.copy();freshB=B.copy()
    for grid,arr in [(a,freshA),(b,freshB)]:
        if 'observed_hours' in grid:
            ages=dt.datetime.fromisoformat(grid['date']).timestamp()/3600-np.array(grid['observed_hours'],float).reshape(shape)
            arr[(ages>24)|~np.isfinite(ages)]=np.nan
    m=match(freshA[::stride,::stride],freshB[::stride,::stride],r=min(10,max(2,min(shape)//(4*stride))))
    if m is None:return []
    y,x,score=m; y*=stride/days;x*=stride/days
    # Reject unusually fast translations (> 100 km/day).
    if np.hypot(y*b['dy']*111,x*b['dx']*111*np.cos(np.deg2rad(b['north']-b['h']*b['dy']/2)))>100:return []
    yy,xx=np.indices(shape,dtype=float); out=[]
    for lead in (1,2):
      coords=[yy-y*lead,xx-x*lead]; vals=map_coordinates(np.nan_to_num(B),coords,order=1,mode='constant',cval=0); coverage=map_coordinates(np.isfinite(B).astype(float),coords,order=1,mode='constant',cval=0)
      # Never extend into currently unknown cells (including land); conservative cloud mask.
      ok=(coverage>.999)&np.isfinite(B)
      fallback=np.isfinite(B)&~ok
      vals[fallback]=B[fallback]
      ok=ok|fallback
      source_age=np.array(b.get("observed_hours",[None]*B.size),float).reshape(shape)
      obs=map_coordinates(np.nan_to_num(source_age),coords,order=0,mode="constant",cval=0)
      obs[fallback]=source_age[fallback]
      filled=map_coordinates(np.asarray(b.get("filled",[0]*B.size),float).reshape(shape),coords,order=0,mode="constant",cval=1)>0
      filled=filled|fallback
      date=dt.datetime.combine(t.astimezone(ZONE).date()+dt.timedelta(days=lead),dt.time(12),ZONE).astimezone(UTC)
      out.append({**{k:b[k] for k in KEYS},'date':date.isoformat(),'kind':'forecast','base':b['date'],'source':'Experimental Himawari front-pattern translation','lead':lead,'match_score':round(score,3),'shift_cells_per_day':[round(y,3),round(x,3)],'observed_hours':[round(float(v),3) if valid and np.isfinite(v) and v>0 else None for v,valid in zip(obs.ravel(),ok.ravel())],'filled':[int(v and valid) for v,valid in zip(filled.ravel(),ok.ravel())],'values':[round(float(v),2) if valid else None for v,valid in zip(vals.ravel(),ok.ravel())]})
    return out

def main():
    folder=ROOT/'noon'; folder.mkdir(parents=True,exist_ok=True)
    grids=[json.loads(p.read_text()) for p in sorted(folder.glob('????-??-??.json'))][-2:]
    result=forecast(grids); write(folder/'forecast.json',{'frames':result}); print('Front forecasts:',len(result))
if __name__=='__main__':main()
