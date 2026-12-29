"""Fetch monthly Sentinel-2 L2A (clearest scene over the box) and Sentinel-1 RTC (one fixed orbit per box). Resumable."""
import requests,sys,json,os,calendar,threading,time,collections,concurrent.futures as cf,numpy as np
from geotiff import tif
from safe_files import save as keep, swap
OUT=sys.argv[1]; names=sys.argv[2].split(','); A='https://planetarycomputer.microsoft.com/api'
BOX={'furjan':(55.1165,25.0140,55.1605,25.0415)}
for k,(x,y) in dict(verdes=(55.3758125,25.0798125),village=(55.117054,25.034937),mall=(55.23968,25.1016),como=(55.14543,25.11116),naya=(55.287229,25.157254),frond=(55.000749,25.018663)).items(): BOX[k]=(round(x-.00635,5),round(y-.00578,5),round(x+.00635,5),round(y+.00578,5))
if len(sys.argv)>4: BOX.update({k:tuple(v) for k,v in json.load(open(sys.argv[4])).items()})  # extra areas from the pipeline
L=threading.local()
def get(u,p=None):
    if not hasattr(L,'s'): L.s=requests.Session()
    for i in range(4):
        try:
            r=L.s.get(A+u,params=p,timeout=45); r.raise_for_status(); return r
        except requests.RequestException:
            if i==3: raise
            time.sleep(2*(i+1))
def dims(b): return round((b[2]-b[0])*10090),round((b[3]-b[1])*11080)
def save(n,col,item,keys,fn):
    b=BOX[n]; w,h=dims(b)
    d=get(f'/data/v1/item/bbox/{",".join(map(str,b))}/{w}x{h}.tif',[('collection',col),('item',item)]+[('assets',k) for k in keys]).content
    if d[:4]!=b'II*\0': raise ValueError('not tiff')
    open(fn,'wb').write(d); a=tif(fn)
    if a.shape!=(len(keys)+1,h,w): raise ValueError(a.shape)
    return a
def search(n,col,a,b):
    return get('/stac/v1/search',{'collections':col,'bbox':','.join(map(str,BOX[n])),'datetime':f'{a}T00:00:00Z/{b}T23:59:59Z','limit':100}).json()['features']
def orbit(n):
    c=collections.Counter(x['properties'].get('sat:relative_orbit') for x in search(n,'sentinel-1-rtc','2024-01-01','2024-04-30') if x['properties'].get('sat:orbit_state')=='descending'); return 166 if 166 in c else c.most_common(1)[0][0]
def job(n,m,kind,orb):
    y,mo=map(int,m.split('-')); fn=f'{OUT}/{n}-{kind}-{m}'
    if os.path.exists(fn+'.json'): return 'cached'
    col='sentinel-2-l2a' if kind=='s2' else 'sentinel-1-rtc'
    f=search(n,col,f'{m}-01',f'{m}-{calendar.monthrange(y,mo)[1]}'); tmp=fn+'.tmp'
    if kind=='s2':
        f=[x for x in f if x['properties'].get('s2:nodata_pixel_percentage',0)<70 and x['properties'].get('eo:cloud_cover',100)<60]
        f.sort(key=lambda x:(round(x['properties'].get('eo:cloud_cover',100)/5),abs(int(x['properties']['datetime'][8:10])-15))); best=None
        for x in f[:5]:
            q=save(n,col,x['id'],['SCL'],tmp)[0]; c=float(np.isin(q,[2,4,5,6,7,11]).mean())
            if best is None or c>best[0]: best=(c,x)
            if c>.985: break
        if not best or best[0]<.6: return 'none'
        clear,x=best; keys=['B02','B03','B04','B08','B11','SCL']
    else:
        f=[x for x in f if x['properties'].get('sat:relative_orbit')==orb and {'vv','vh'}<=x['assets'].keys()]
        f.sort(key=lambda x:abs(int(x['properties']['datetime'][8:10])-15)); keys=['vv','vh']; clear=None
        if not f: return 'none'
        x=f[0]
        a=save(n,col,x['id'],keys,tmp)
        if (a[-1]>0).mean()<.9 and len(f)>1: x=f[1]
    a=save(n,col,x['id'],keys,tmp); os.remove(tmp)
    if (a[-1]>0).mean()<.9: return 'partial'
    np.savez_compressed(tmp+'.npz',a=a[:-1],mask=a[-1]>0); swap(tmp+'.npz',fn+'.npz')
    p=x['properties']; keep(fn+'.json',dict(site=n,month=m,date=p['datetime'][:10],scene=x['id'],clear=clear,baseline=p.get('s2:processing_baseline'),orbit=p.get('sat:relative_orbit'),bbox=BOX[n],bands=keys,source=f'{A}/stac/v1/collections/{col}/items/{x["id"]}'))
    return 'ok'
def main():
    os.makedirs(OUT,exist_ok=True); C=collections.Counter(); bad=[]; t=time.time()
    months=[f'{y}-{m:02}' for y in range(2016,2027) for m in range(1,13)]
    if len(sys.argv)>3: months=sys.argv[3].split(',')
    orbs={n:orbit(n) for n in names}; print(orbs)
    with cf.ThreadPoolExecutor(int(sys.argv[5]) if len(sys.argv)>5 else 8) as ex:
        fs={ex.submit(job,n,m,k,orbs[n]):(n,m,k) for n in names for m in months for k in('s2','s1')}
        for f in cf.as_completed(fs):
            try: r=f.result()
            except Exception as e: r='err '+type(e).__name__; print(fs[f],str(e)[:150])
            C[fs[f][0]+' '+fs[f][2]+' '+r]+=1
            if r not in('ok','cached'): bad.append(' '.join(fs[f]))
    print(dict(C)); print(sorted(bad)); print(round(time.time()-t),'s')
main()
