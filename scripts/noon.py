"""NSW noon composite from quality-screened Himawari observations. No spatial gap filling."""
import datetime as dt, pathlib, json
from zoneinfo import ZoneInfo
import numpy as np
ROOT=pathlib.Path(__file__).resolve().parents[1]/'data'
ZONE=ZoneInfo('Australia/Sydney'); UTC=dt.timezone.utc
KEYS=('w','h','north','west','dx','dy')
def write(p,o):
    t=p.with_suffix('.tmp'); t.write_text(json.dumps(o,separators=(',',':'),allow_nan=False)); t.replace(p)
def combine(frames,target):
    candidates=sorted([(abs((t-target).total_seconds()),t,g) for t,g in frames if abs((t-target).total_seconds())<=21600],key=lambda x:x[0])
    if not candidates:return None
    ref=candidates[0][2]; n=ref['w']*ref['h']; vals=np.full(n,np.nan); ages=np.full(n,np.nan); used=[]
    for delta,t,g in candidates:
        if any(g[k]!=ref[k] for k in KEYS):continue
        a=np.array(g['values'],dtype=float); take=~np.isfinite(vals)&np.isfinite(a)&(a>-3)&(a<40)
        if take.any():
            vals[take]=a[take]; ages[take]=(t-target).total_seconds()/3600; used.append(t.isoformat())
    if not used:return None
    return {**{k:ref[k] for k in KEYS},'date':target.isoformat(),'kind':'noon','source':'NOAA Himawari-9 / nearest valid observation within ±6h of NSW noon','values':[round(float(v),2) if np.isfinite(v) else None for v in vals], 'offset_hours':[round(float(v),2) if np.isfinite(v) else None for v in ages], 'observations':sorted(used), 'valid_count':int(np.isfinite(vals).sum())}
def main():
    out=ROOT/'noon';out.mkdir(parents=True,exist_ok=True); frames=[]
    for p in sorted((ROOT/'hourly').glob('20*T*Z.json')):
        try:
            g=json.loads(p.read_text());t=dt.datetime.fromisoformat(g['date']); assert len(g['values'])==g['w']*g['h'];frames.append((t,g))
        except (ValueError,KeyError,TypeError,AssertionError,OSError) as e:print(p,e)
    now=dt.datetime.now(UTC); today=now.astimezone(ZONE).date()
    for day in sorted({t.astimezone(ZONE).date() for t,g in frames}):
        target=dt.datetime.combine(day,dt.time(12),ZONE).astimezone(UTC)
        if target>now:continue
        p=out/(str(day)+'.json'); g=combine(frames,target)
        if not g:continue
        if p.exists():
            old=json.loads(p.read_text()); same=all(old[k]==g[k] for k in KEYS)
            if same and 'offset_hours' in old:
                for i,a in enumerate(old['offset_hours']):
                    b=g['offset_hours'][i]
                    if a is not None and (b is None or abs(a)<abs(b)):
                        g['offset_hours'][i]=a;g['values'][i]=old['values'][i]
                g['observations']=sorted(set(old['observations']+g['observations']));g['valid_count']=sum(v is not None for v in g['values'])
        # Carry only earlier observations; preserve per-cell source time.
        stamp=target.timestamp()/3600
        g['observed_hours']=[stamp+a if a is not None else None for a in g['offset_hours']]
        previous=sorted(q for q in out.glob('????-??-??.json') if q.stem<str(day))
        if previous:
            prior=json.loads(previous[-1].read_text())
            if all(prior[k]==g[k] for k in KEYS):
                pa=prior.get('observed_hours') or [dt.datetime.fromisoformat(prior['date']).timestamp()/3600+a if a is not None else None for a in prior.get('offset_hours',[])]
                for i,a in enumerate(pa):
                    if g['values'][i] is None and a is not None and a<=stamp and prior['values'][i] is not None:
                        g['values'][i]=prior['values'][i];g['observed_hours'][i]=a;g['offset_hours'][i]=a-stamp
        g['valid_count']=sum(v is not None for v in g['values'])
        write(p,g);print('Noon chart',day,g['valid_count'])
    dates=[]
    for p in sorted(out.glob('????-??-??.json')):
        if dt.date.fromisoformat(p.stem)<today-dt.timedelta(days=13):p.unlink()
        else:dates.append(p.stem)
    if dates:write(out/'index.json',{'dates':dates})
if __name__=='__main__':main()
