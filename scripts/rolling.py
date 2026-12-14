"""Persist most recent valid observation independently for each cell."""
import json, datetime as dt
import numpy as np
from noon import ROOT,KEYS,write

def merge(frames,old=None):
    if not frames:return old
    ref=frames[-1];n=ref['w']*ref['h'];v=np.full(n,np.nan);a=np.full(n,np.nan)
    if old and all(old[k]==ref[k] for k in KEYS) and len(old.get('observed_hours',[]))==n:
        v=np.array(old['values'],float);a=np.array(old['observed_hours'],float)
    for g in frames:
        if any(g[k]!=ref[k] for k in KEYS):continue
        stamp=dt.datetime.fromisoformat(g['date']).timestamp()/3600
        x=np.array(g['values'],float);take=np.isfinite(x)&(~np.isfinite(a)|(stamp>=a));v[take]=x[take];a[take]=stamp
    return {**{k:ref[k] for k in KEYS},'date':max(ref['date'],old['date']) if old else ref['date'],'kind':'filtered','source':'NOAA Himawari rolling latest valid observations','values':[round(float(x),2) if np.isfinite(x) else None for x in v],'observed_hours':[round(float(x),3) if np.isfinite(x) else None for x in a]}
if __name__=='__main__':
    p=ROOT/'rolling.json';old=json.loads(p.read_text()) if p.exists() else None
    frames=[json.loads(x.read_text()) for x in sorted((ROOT/'hourly').glob('20*T*Z.json'))];g=merge(frames,old)
    if g:write(p,g)
