import csv, io, json, pathlib, urllib.request, urllib.parse, urllib.error, datetime, math, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]; OUT=ROOT/'data'; OUT.mkdir(exist_ok=True)
BASES=['https://upwell.pfeg.noaa.gov','https://coastwatch.pfeg.noaa.gov','https://erddap.marine.usf.edu','https://erddap.riddc.brown.edu']
def fetch(day):
    q=f'analysed_sst[{day}][(-38):4:(-28)][(149):4:(156.5)]'
    for base in BASES:
        try:
            url=base+'/erddap/griddap/jplMURSST41.csv?'+urllib.parse.quote(q,safe='[]():,')
            print('Request:',url,flush=True)
            req=urllib.request.Request(url,headers={'User-Agent':'ReelChartsNSW/2.1','Accept':'text/csv'})
            with urllib.request.urlopen(req,timeout=100) as r: rows=list(csv.reader(io.StringIO(r.read().decode())))
            records=rows[2:]; ys=sorted({float(r[1]) for r in records},reverse=True); xs=sorted({float(r[2]) for r in records}); 
            if len(xs)<=100 or len(ys)<=100: raise ValueError(f'Unexpected grid: {len(xs)} x {len(ys)}')
            vals={ (float(r[1]),float(r[2])):float(r[3]) for r in records }; values=[round(v,2) if math.isfinite(v:=vals.get((y,x),float('nan'))) and -3<v<40 else None for y in ys for x in xs]; assert sum(v is not None for v in values)>1000
            return dict(date=records[0][0][:10],kind='analysis',north=ys[0],west=xs[0],dy=round(ys[0]-ys[1],5),dx=round(xs[1]-xs[0],5),w=len(xs),h=len(ys),values=values)
        except urllib.error.HTTPError as e: print(base, e, e.read(2000).decode(errors='replace'),file=sys.stderr,flush=True)
        except Exception as e: print(base,repr(e),file=sys.stderr,flush=True)
    raise RuntimeError('All data mirrors failed; see HTTP errors above')
def write(path,obj):
    temp=path.with_suffix('.tmp'); temp.write_text(json.dumps(obj,separators=(',',':'),allow_nan=False)); temp.replace(path)
def main():
    latest=fetch('(last)'); d=datetime.date.fromisoformat(latest['date']); write(OUT/f'{d}.json',latest)
    for n in range(1,7):
        day=d-datetime.timedelta(days=n); p=OUT/f'{day}.json'
        if p.exists(): continue
        try: write(p,fetch(f'({day}T09:00:00Z)'))
        except Exception as e: print(day,e,file=sys.stderr)
    dates=[]
    for p in sorted(OUT.glob('????-??-??.json')):
        if p.stem>str(d): continue
        if p.stem<str(d-datetime.timedelta(days=13)): p.unlink(); continue
        dates.append(p.stem)
    write(OUT/'index.json',dict(dates=dates,updated=datetime.datetime.now(datetime.timezone.utc).isoformat(),source='NASA JPL MUR v4.1 / NOAA CoastWatch'))
if __name__=='__main__': main()
