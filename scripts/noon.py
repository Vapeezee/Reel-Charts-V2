"""Midday composite; retain actual observation time and provenance per pixel."""
import datetime as dt, pathlib, json
from zoneinfo import ZoneInfo
import numpy as np
ROOT=pathlib.Path(__file__).resolve().parents[1]/'data'
ZONE=ZoneInfo('Australia/Sydney'); UTC=dt.timezone.utc
KEYS=('w','h','north','west','dx','dy')
def write(p,o):
    p.parent.mkdir(parents=True,exist_ok=True); t=p.with_suffix('.tmp'); t.write_text(json.dumps(o,separators=(',',':'),allow_nan=False)); t.replace(p)
def serial(a):return [round(float(x),3) if np.isfinite(x) else None for x in a]
def stamp(g):return dt.datetime.fromisoformat(g['date']).timestamp()/3600
def combine(frames,target,archives=()):
    h=target.timestamp()/3600
    available=[g for t,g in frames if t<=target+dt.timedelta(hours=6)]
    if not available and not archives:return None
    ref=available[-1] if available else archives[-1]
    n=ref['w']*ref['h']; vals=np.full(n,np.nan); times=vals.copy(); used=set()
    def offer(g,raw=False):
        if any(g.get(k)!=ref[k] for k in KEYS):return
        v=np.asarray(g['values'],float)
        if len(v)!=n:return
        if raw:a=np.full(n,stamp(g))
        elif len(g.get('observed_hours',[]))==n:a=np.asarray(g['observed_hours'],float)
        elif len(g.get('offset_hours',[]))==n:a=stamp(g)+np.asarray(g['offset_hours'],float)
        else:return
        valid=np.isfinite(v)&(v>-3)&(v<40)&np.isfinite(a)&(a<=h+6)&(a<=dt.datetime.now(UTC).timestamp()/3600)
        near=np.abs(a-h)<=6; oldnear=np.abs(times-h)<=6
        take=valid&(~np.isfinite(times)|(near&~oldnear)|(near&oldnear&(np.abs(a-h)<np.abs(times-h)))|(~near&~oldnear&(a>times)))
        vals[take]=v[take];times[take]=a[take]
        if take.any():used.add(g['date'])
    for g in archives:offer(g)
    for g in available:offer(g,True)
    if not np.isfinite(vals).any():return None
    return {**{k:ref[k] for k in KEYS},'date':target.isoformat(),'kind':'noon','source':'NOAA Himawari-9 noon composite with historical carry-forward','values':serial(vals),'observed_hours':serial(times),'offset_hours':serial(times-h),'filled':[int(x) if np.isfinite(t) else 0 for x,t in zip(np.abs(times-h)>6,times)],'observations':sorted(used),'valid_count':int(np.isfinite(vals).sum())}
def main():
    out=ROOT/'noon';out.mkdir(parents=True,exist_ok=True);frames=[]
    for p in sorted((ROOT/'hourly').glob('20*T*Z.json')):
        try:
            g=json.loads(p.read_text());frames.append((dt.datetime.fromisoformat(g['date']),g))
        except (ValueError,KeyError,OSError) as e:print(p,e)
    now=dt.datetime.now(UTC); today=now.astimezone(ZONE).date()
    archives=[json.loads(p.read_text()) for p in sorted(out.glob('????-??-??.json'))]
    rolling=ROOT/'rolling.json'
    if rolling.exists():archives.append(json.loads(rolling.read_text()))
    # Also revisit existing days so old gaps are repaired using only observations available by that day's cutoff.
    days={t.astimezone(ZONE).date() for t,g in frames}|{dt.date.fromisoformat(p.stem) for p in out.glob('????-??-??.json')}|{today}
    for day in sorted(days):
        if day<today-dt.timedelta(days=13):continue
        target=dt.datetime.combine(day,dt.time(12),ZONE).astimezone(UTC)
        if target>now:continue
        g=combine(frames,target,archives)
        if g:write(out/(str(day)+'.json'),g);archives.append(g);print('Noon chart',day,g['valid_count'], 'carried',sum(g['filled']))
    dates=[]
    for p in sorted(out.glob('????-??-??.json')):
        if dt.date.fromisoformat(p.stem)<today-dt.timedelta(days=13):p.unlink()
        else:dates.append(p.stem)
    if dates:write(out/'index.json',{'dates':dates})
if __name__=='__main__':main()
