"""Build one contact sheet of dated Esri Wayback captures per site, plus map base and thumbnails.

Local student research only: these images must not go to the public repository.
Dates are Esri's SRC_DATE for the zoom level actually downloaded.
"""
import collections, concurrent.futures as cf, contextlib, io, json, math, os, sys, threading, time
from pathlib import Path
from urllib.parse import urlencode
import requests
from PIL import Image

PROJECT = Path(__file__).resolve().parent.parent
SAT = PROJECT/'Images'/'Satellite'
CACHE, DEADLINE = None, 0
SIZE = 512
OTHERS = {'village': (55.117054, 25.034937), 'verdes': (55.3758125, 25.0798125), 'mall': (55.23968, 25.1016),
          'como': (55.14543, 25.11116), 'naya': (55.287229, 25.157254), 'frond': (55.000749, 25.018663)}
config, zooms = {}, {}
GATE = contextlib.nullcontext()   # run_pipeline.py puts one shared limit here, so several areas together ask Esri no faster than one


def setup(cache, seconds, releases, index):
    """Tile cache folder, time limit, Esri release list and capture-date index."""
    global CACHE, DEADLINE, config, zooms
    CACHE = Path(cache); CACHE.mkdir(parents=True, exist_ok=True)
    DEADLINE = time.time() + seconds
    config, zooms = releases, index


OLD_CONFIG = lambda: json.loads((PROJECT/'Data'/'esri-fresh-config-2026-11-19.json').read_text(encoding='utf-8-sig'))
OLD_ZOOMS = lambda: json.loads((PROJECT/'Data'/'wayback-zoom-index-2026-12-22.json').read_text())
L = threading.local()


def pixel(lon, lat, z):
    n = 256*2**z
    return (lon+180)/360*n, (1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n


def dated(area, z):
    """Newest release for each capture date that Esri lists at zoom z."""
    best = {}
    for key, v in zooms[area].items():
        rows = [r for r in v['rows'] if r[1] <= z <= r[2]]
        if not rows:
            continue
        d = rows[0][0]; d = f'{d[:4]}-{d[4:6]}-{d[6:]}'
        if d <= v['release'] and (d not in best or v['release'] > best[d]['release']):
            best[d] = dict(date=d, release=v['release'], key=key, provider=rows[0][3], resolution=rows[0][4])
    return [best[d] for d in sorted(best)]


def merged(area, z):
    """All dates at the site zoom, plus dates Esri only lists at the other zoom (each keeps its own zoom)."""
    out = {d['date']: dict(d, z=35-z) for d in dated(area, 35-z)}
    out.update({d['date']: dict(d, z=z) for d in dated(area, z)})
    return [out[d] for d in sorted(out)]


def window(pt, z, dz):
    n = round(SIZE*2**(dz-z)); x, y = pixel(*pt, dz)
    return dz, round(x-n/2), round(y-n/2), n, n


def tile(t):
    key, z, x, y = t
    f = CACHE/f'{key}-{z}-{x}-{y}.jpg'
    if f.exists():
        return True
    if time.time() > DEADLINE:
        return False
    if not hasattr(L, 's'): L.s = requests.Session()
    url = config[key]['itemURL'].replace('{level}', str(z)).replace('{row}', str(y)).replace('{col}', str(x))
    for _ in range(3):
        try:
            with GATE:
                r = L.s.get(url, timeout=15)
            r.raise_for_status()
            part = f.with_name(f'{f.name}.{os.getpid()}-{threading.get_ident()}')   # nobody can read a half-written tile
            part.write_bytes(r.content)
            try: part.replace(f)
            except PermissionError:   # another area just saved the same tile and is reading it
                part.unlink()
                if not f.exists(): raise requests.RequestException('tile not saved')
            return True
        except requests.RequestException: time.sleep(.5)
    return False


def tiles(key, z, x0, y0, w, h):
    return [(key, z, x, y) for x in range(int(x0//256), int((x0+w-1)//256)+1) for y in range(int(y0//256), int((y0+h-1)//256)+1)]


def crop(key, z, x0, y0, w, h):
    im = Image.new('RGB', (w, h))
    for k, z, x, y in tiles(key, z, x0, y0, w, h):
        with Image.open(CACHE/f'{k}-{z}-{x}-{y}.jpg') as t: im.paste(t.convert('RGB'), (round(x*256-x0), round(y*256-y0)))
    return im


def sheets(sites, area_key, box, thumb_name):
    """One contact sheet per site, one thumbnail sheet and one base map for the area."""
    plan = {}
    need = set()
    for sid, area, pt, z in sites:
        px, py = pixel(*pt, z)
        plan[sid] = (area, pt, z, round(px-SIZE/2), round(py-SIZE/2), merged(area, z))
        for d in plan[sid][5]: need.update(tiles(d['key'], *window(pt, z, d['z'])))
    base = dated(area_key, 17)[-1]
    bx0, by0 = pixel(box[0], box[3], 17); bx1, by1 = pixel(box[2], box[1], 17)
    bw, bh = round(bx1-bx0), round(by1-by0)
    need.update(tiles(base['key'], 17, bx0, by0, bw, bh))
    todo = [t for t in need if not (CACHE/'-'.join(map(str, t))).with_suffix('.jpg').exists()]
    print(len(need), 'tiles,', len(todo), 'to fetch', {z: len(dated(area_key, z)) for z in (17, 18)}, flush=True)
    with cf.ThreadPoolExecutor(12) as ex: ok = list(ex.map(tile, todo))
    if not all(ok):
        print('incomplete', ok.count(False)); return None
    out, thumbs = {}, []
    for sid, (area, pt, z, x0, y0, dates) in plan.items():
        kept, ims, last = [], [], None
        for d in dates:
            im = crop(d['key'], *window(pt, z, d['z']))
            if im.width != SIZE: im = im.resize((SIZE, SIZE), Image.LANCZOS)
            small = im.convert('L').resize((32, 32)); lo, hi = small.getextrema()
            if hi-lo < 12 or last == small.tobytes(): continue   # blank or repeated picture
            last = small.tobytes(); kept.append(d); ims.append(im)
        cols = 4
        sheet = Image.new('RGB', (SIZE*cols, SIZE*-(-len(ims)//cols)))
        for i, im in enumerate(ims): sheet.paste(im, (i % cols*SIZE, i//cols*SIZE))
        name = f'ms-hr-{sid}.jpg'; sheet.save(SAT/name, quality=76, optimize=True)
        span = round(SIZE*156543.03*math.cos(math.radians(pt[1]))/2**z)
        out[sid] = dict(file=name, columns=cols, span=span, zoom=z, dates=[dict(date=d['date'], release=d['release'], provider=d['provider'], resolution=d['resolution'],
                        url='https://livingatlas.arcgis.com/wayback/#'+urlencode(dict(active=d['key'], mapCenter=f'{pt[0]},{pt[1]},{d["z"]}'))) for d in kept])
        thumbs.append((sid, ims[-1].crop((0, 85, 512, 426)).resize((300, 200), Image.LANCZOS)))
    cols = 12
    sheet = Image.new('RGB', (300*cols, 200*-(-len(thumbs)//cols)))
    for i, (_, im) in enumerate(thumbs): sheet.paste(im, (i % cols*300, i//cols*200))
    sheet.save(SAT/thumb_name, quality=78, optimize=True)
    crop(base['key'], 17, round(bx0), round(by0), bw, bh).save(SAT/f'ms-map-{area_key}.jpg', quality=80, optimize=True)
    return dict(sites=out, thumbs=dict(file=thumb_name, columns=cols, count=len(thumbs), order=[t[0] for t in thumbs]),
                  maps={area_key: dict(file=f'ms-map-{area_key}.jpg', width=bw, height=bh, bbox=list(box), date=base['date'], release=base['release'])})


def main():
    setup(sys.argv[1], float(sys.argv[2]), OLD_CONFIG(), OLD_ZOOMS())
    sites = []
    for p in json.loads((PROJECT/'Data'/'al-furjan-projects-2026-12-22.json').read_text(encoding='utf-8')):
        if p['point']: sites.append((p['id'], 'furjan', p['point'], 17 if p['kind'] == 'Community' else 18))
    sites.append(('exploratory', 'furjan', (55.14615, 25.033904), 18))
    sites += [(k, k, v, 17) for k, v in OTHERS.items()]
    result = sheets(sites, 'furjan', [55.1130, 25.0130, 55.1610, 25.0425], 'ms-thumbs.jpg')
    if not result: return 1
    out, thumbs = result['sites'], result['thumbs']['order']
    (PROJECT/'Data'/'site-frames-2026-12-22.json').write_text(json.dumps(result, separators=(',', ':')))
    print({k: len(v['dates']) for k, v in out.items() if not k.startswith('af-')}, collections.Counter(len(v['dates']) for k, v in out.items()), out['af-2395']['dates'][0], [d['date'] for d in out['af-2395']['dates']])

if __name__ == '__main__': raise SystemExit(main())
