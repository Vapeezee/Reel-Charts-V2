"""NOAA Himawari-9 hourly NSW subset. No synthetic observations."""
import datetime as dt, json, pathlib, re, urllib.request, urllib.parse, xml.etree.ElementTree as ET
import numpy as np
from netCDF4 import Dataset
ROOT=pathlib.Path(__file__).resolve().parents[1]/'data'/'hourly'; ROOT.mkdir(parents=True,exist_ok=True)
HOST='https://coastwatch.noaa.gov'; CAT=HOST+'/thredds/catalog/gridH09AHINRTL3CWW00/catalog.xml'
NOW=dt.datetime.now(dt.timezone.utc); cutoff=NOW-dt.timedelta(hours=48)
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
def extract(stamp,path):
 url=HOST+'/thredds/dodsC/'+path.lstrip('/')
 with Dataset(url) as ds:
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
 found=discover(); print('Recent granules:',len(found),flush=True)
 missing=[(s,p) for s,p in found if not (ROOT/(s.strftime('%Y%m%dT%H%M%SZ')+'.json')).exists()]
 for stamp,path in missing[:8]:
  try:
   frame=extract(stamp,path); write(ROOT/(stamp.strftime('%Y%m%dT%H%M%SZ')+'.json'),frame); print('Saved',stamp,flush=True)
  except Exception as e: print('Granule failed',stamp,repr(e),flush=True)
 files=[]
 for p in sorted(ROOT.glob('20*T*Z.json')):
  stamp=dt.datetime.strptime(p.stem,'%Y%m%dT%H%M%SZ').replace(tzinfo=dt.timezone.utc)
  if stamp>=cutoff: files.append(p.stem)
 if files:
  for p in ROOT.glob('20*T*Z.json'):
   if p.stem not in files: p.unlink()
 if not files: raise RuntimeError('No hourly charts available; inspect catalog/granule errors')
 write(ROOT/'index.json',dict(files=files,updated=NOW.isoformat()))
if __name__=='__main__': main()
