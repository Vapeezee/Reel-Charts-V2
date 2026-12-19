"""NOAA Himawari-9 hourly NSW subset. No synthetic observations."""
import datetime as dt, json, pathlib, re, urllib.request, urllib.parse, xml.etree.ElementTree as ET
import numpy as np
from html.parser import HTMLParser
import tempfile, shutil, time
from contextlib import contextmanager
ROOT=pathlib.Path(__file__).resolve().parents[1]/'data'/'hourly'; ROOT.mkdir(parents=True,exist_ok=True)
HOST='https://coastwatch.noaa.gov'; CAT=HOST+'/thredds/catalog/gridH09AHINRTL3CWW00/catalog.xml'
NOW=dt.datetime.now(dt.timezone.utc); cutoff=NOW-dt.timedelta(days=7)
def write(p,o):
 t=p.with_suffix('.tmp'); t.write_text(json.dumps(o,separators=(',',':'),allow_nan=False)); t.replace(p)
def discover():
 queue=[(CAT,0)]; seen=set(); found={}
 while queue and len(seen)<45:
  url,depth=queue.pop(0)
  if url in seen: continue
  seen.add(url)
  try:
   with urllib.request.urlopen(url,timeout=25) as r: root=ET.fromstring(r.read())
  except Exception as e: print('Catalog error',url,e,flush=True); continue
  for el in root.iter():
   path=el.get('urlPath',''); m=re.search(r'(20\d{12})',path.split('/')[-1])
   if m and path.endswith('.nc'):
    try: stamp=dt.datetime.strptime(m[1],'%Y%m%d%H%M%S').replace(tzinfo=dt.timezone.utc)
    except ValueError: continue
    if cutoff<=stamp<=NOW: found[stamp]=path
   if el.tag.endswith('catalogRef') and depth<4:
    href=el.get('{http://www.w3.org/1999/xlink}href',''); title=el.get('{http://www.w3.org/1999/xlink}title',''); label=href+' '+title
    years=set(re.findall(r'(?<!\d)(20\d{2})(?!\d)',label)); allowed={str(NOW.year),str(cutoff.year)}
    if years and not years&allowed: continue
    # Catalogs may be grouped by year/month/day or rolling date; newest first.
    target=urllib.parse.urljoin(url,href)
    if href and target.startswith(HOST+'/thredds/catalog/'): queue.append((target,depth+1))
  queue.sort(key=lambda x:(x[1], ''.join(chr(255-ord(c)) if ord(c)<256 else c for c in x[0])))
 return sorted(found.items(),reverse=True)
DIRECT=HOST+'/data/pub0014/coastwatch/sst/nrt/ahi/h09/l3c/'
class Links(HTMLParser):
 def __init__(self):
  super().__init__()
  self.urls=[]
 def handle_starttag(self,tag,attrs):
  href=dict(attrs).get('href')
  if tag=='a' and href:self.urls.append(href)

def direct():
 # Follow actual NOAA directory links, allowing year/day-of-year or flat layouts.
 queue=[DIRECT]; seen=set(); found={}
 days=[NOW.date()-dt.timedelta(days=i) for i in range(8)]
 years={d.strftime('%Y') for d in days}
 dates={d.strftime(fmt) for d in days for fmt in ('%j','%Y%j','%Y%m%d','%Y-%m-%d','%m','%d','%Y%m')}
 while queue and len(seen)<22:
  url=queue.pop(0)
  if url in seen:continue
  seen.add(url)
  try:
   parser=Links()
   with urllib.request.urlopen(url,timeout=15) as resp:parser.feed(resp.read().decode('utf8','replace'))
  except Exception as e:
   print('Directory error',url,e,flush=True);continue
  sub=[]
  for href in parser.urls:
   target=urllib.parse.urljoin(url,href)
   if not target.startswith(url) or '?' in target or '#' in target:continue
   name=target.rstrip('/').split('/')[-1]
   if target.endswith('/') and target!=url:
    if not name.isdigit() or name in years|dates:sub.append(target)
    continue
   m=re.match(r'(20\d{12}).*L3C.*[.]nc$',name,re.I)
   if not m:continue
   try:stamp=dt.datetime.strptime(m[1],'%Y%m%d%H%M%S').replace(tzinfo=dt.timezone.utc)
   except ValueError:continue
   if cutoff<=stamp<=NOW:found[stamp]=target
  queue=sorted(set(sub),reverse=True)+queue
 return sorted(found.items(),reverse=True)

@contextmanager
def dataset(path):
 from netCDF4 import Dataset
 if not path.startswith(DIRECT):
  with Dataset(HOST+'/thredds/dodsC/'+path.lstrip('/')) as ds:yield ds
  return
 with tempfile.TemporaryDirectory() as folder:
  file=pathlib.Path(folder)/'hour.nc'
  for attempt in range(2):
   try:
    with urllib.request.urlopen(path,timeout=45) as src,file.open('wb') as out:
     shutil.copyfileobj(src,out)
    break
   except OSError:
    if attempt:raise
    time.sleep(2)
  with Dataset(str(file)) as ds:yield ds

def extract(stamp,path):
 with dataset(path) as ds:
  lat=np.asarray(ds.variables['lat'][:]); lon=np.asarray(ds.variables['lon'][:]); yi=np.where((lat>=-38)&(lat<=-28))[0]; xi=np.where((lon>=149)&(lon<=156.5))[0]
  if len(yi)<2 or len(xi)<2: raise ValueError('NSW outside grid')
  y=slice(yi[0],yi[-1]+1); x=slice(xi[0],xi[-1]+1)
  def read(name):
   v=ds.variables[name]; return np.ma.asarray(v[0,y,x] if v.ndim==3 else v[y,x],dtype=float).filled(np.nan)
  temp=read('sea_surface_temperature'); q=read('quality_level'); temp=temp-273.15 if str(ds.variables['sea_surface_temperature'].units).lower() in ('k','kelvin') else temp
  ys=lat[y]; xs=lon[x]
  if ys[0]<ys[-1]: ys=ys[::-1]; temp=temp[::-1]; q=q[::-1]
  if xs[0]>xs[-1]: xs=xs[::-1]; temp=temp[:,::-1]; q=q[:,::-1]
  good=np.isfinite(temp)&(temp>-3)&(temp<40)&(q>=4)
  if not np.any(good): print('Entire frame has no reliable SST',stamp,flush=True)
  values=[round(float(v),2) if ok else None for v,ok in zip(temp.ravel(),good.ravel())]
  return dict(date=stamp.isoformat(),kind='hourly',source='NOAA ACSPO Himawari-9 L3C',north=float(ys[0]),west=float(xs[0]),dy=round(float(ys[0]-ys[1]),5),dx=round(float(xs[1]-xs[0]),5),w=len(xs),h=len(ys),values=values)
def main():
 saved=0
 def retrieve(items,label):
  nonlocal saved
  print(label,'recent granules:',len(items),flush=True)
  attempts=0
  for stamp,path in items:
   dest=ROOT/(stamp.strftime('%Y%m%dT%H%M%SZ')+'.json')
   if dest.exists():continue
   if attempts>=8 or saved>=8:break
   attempts+=1
   try:
    frame=extract(stamp,path)
    write(dest,frame);saved+=1
    print('Saved',label,stamp,flush=True)
   except Exception as e:print('Granule failed',stamp,repr(e),flush=True)
 primary=discover()
 retrieve(primary,'THREDDS')
 if not primary or primary[0][0]<NOW-dt.timedelta(hours=6) or not (ROOT/(primary[0][0].strftime('%Y%m%dT%H%M%SZ')+'.json')).exists():
  saved=0
  retrieve(direct(),'NOAA HTTPS')
 paths=sorted(ROOT.glob('20*T*Z.json'))
 newest=None
 for p in reversed(paths):
  try:
   g=json.loads(p.read_text())
   stamp=dt.datetime.fromisoformat(g['date'])
   if stamp<=NOW and len(g['values'])==g['w']*g['h'] and any(x is not None for x in g['values']):
    newest=stamp;break
  except (OSError,ValueError,KeyError,TypeError):continue
 if newest is None:raise RuntimeError('No usable SST. Retaining previous archive.')
 # Keep a week relative to the last usable frame through outages.
 limit=min(cutoff,newest-dt.timedelta(days=7)).strftime('%Y%m%dT%H%M%SZ')
 files=[p.stem for p in paths if p.stem>=limit]
 write(ROOT/'index.json',dict(files=files,updated=newest.isoformat(),checked=NOW.isoformat()))
 for p in paths:
  if p.stem<limit:p.unlink()
 age=(NOW-newest).total_seconds()/3600
 print(f'Newest usable NSW SST: {newest.isoformat()} ({age:.1f} hours old)',flush=True)
 if age>=12:raise RuntimeError(f'Stale SST: {age:.1f} hours old. Check NOAA retrieval above.')
if __name__=='__main__':main()
