"""Closer photos for each project and a sharp overview for each area, from the capture dates already chosen.

Local student research only: these images must not go to the public repository.
A more detailed level is used only when Esri lists the same capture date there. Otherwise the sharpest level for that date is enlarged.
Run it alone to refresh the original study sites: python fetch_closeups.py
"""
import concurrent.futures as cf, json, math
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from PIL import Image
import fetch_site_frames as photos

CELL = 640        # pixels per close photo
WIDEST = 2000     # pixels across an area photo
STUDY = photos.PROJECT/'Data'/'study-closeups-2026-12-23.json'


def metres(lat, z):
    return 156543.03*math.cos(math.radians(lat))/2**z


def finder(spots):
    """find(date, z): a release whose photo at zoom z has this capture date at every sampled spot."""
    first, *edges = spots
    def find(date, z):
        day = date.replace('-', '')
        dates = lambda rows, k: [r[0] for r in rows.get(k, []) if r[1] <= z <= r[2]]
        for k in first:
            here = dates(first, k)
            if here and here[0] == day and all(k in e and set(dates(e, k)) == set(here) for e in edges):
                return k
    return find


def download(need):
    todo = [t for t in need if not (photos.CACHE/'-'.join(map(str, t))).with_suffix('.jpg').exists()]
    print(f'   {len(need)} closer tiles, {len(todo)} to fetch', flush=True)
    with cf.ThreadPoolExecutor(12) as pool:
        return all(pool.map(photos.tile, todo))


def closeups(sites, find):
    """sites: id -> (point, frames). Adds frames['close'], a sheet with the same dates in the same order."""
    plan, need = {}, set()
    for sid, (pt, f) in sites.items():
        z, cuts = f['zoom']+1, []
        for d in f['dates']:
            q = parse_qs(urlparse(d['url']).fragment)
            key, dz = q['active'][0], int(q['mapCenter'][0].split(',')[2])
            better = find(d['date'], z)
            if better:
                key, dz = better, z
            n = round(CELL*2.0**(dz-z))
            x, y = photos.pixel(*pt, dz)
            cuts.append((key, dz, round(x-n/2), round(y-n/2), n, n))
            need.update(photos.tiles(*cuts[-1]))
        plan[sid] = (z, cuts)
    if not download(need):
        return False
    def draw(sid):
        (z, cuts), (pt, f) = plan[sid], sites[sid]
        cols = f['columns']
        sheet = Image.new('RGB', (CELL*cols, CELL*-(-len(cuts)//cols)))
        for i, c in enumerate(cuts):
            im = photos.crop(*c)
            sheet.paste(im if im.width == CELL else im.resize((CELL, CELL), Image.LANCZOS), (i % cols*CELL, i//cols*CELL))
        name = f'ms-cl-{sid}.jpg'
        sheet.save(photos.SAT/name, quality=82, optimize=True)
        f['close'] = dict(file=name, span=round(CELL*metres(pt[1], z)), sharp=[int(c[1] == z) for c in cuts])
    with cf.ThreadPoolExecutor(4) as pool:
        list(pool.map(draw, plan))
    return True


def overview(slug, box, days, find):
    """One sharp photo of the whole area for each capture date that covers it."""
    (x0, y0), (x1, y1) = photos.pixel(box[0], box[3], 17), photos.pixel(box[2], box[1], 17)
    cut = (17, round(x0), round(y0), round(x1-x0), round(y1-y0))
    chosen = [(d, find(d['date'], 17)) for d in days]
    chosen = [(d, k) for d, k in chosen if k]
    if not download({t for _, k in chosen for t in photos.tiles(k, *cut)}):
        return None
    out = dict(bbox=list(box), dates=[])
    for d, k in chosen:
        im = photos.crop(k, *cut)
        im.thumbnail((WIDEST, WIDEST), Image.LANCZOS)
        name = f"ms-cm-{slug}-{d['date'].replace('-', '')}.jpg"
        im.save(photos.SAT/name, quality=80, optimize=True)
        out.update(width=im.width, height=im.height)
        out['dates'].append(dict(date=d['date'], file=name, satellite=d.get('satellite') or '', provider=d['provider'], key=k))   # key: the Esri release, used by run_pipeline.py and then removed
    return out


def main():
    zooms = photos.OLD_ZOOMS()
    photos.setup(Path.home()/'.milestone-cache'/'tiles', 900, photos.OLD_CONFIG(), zooms)
    frames = json.loads((photos.PROJECT/'Data'/'site-frames-2026-12-22.json').read_text())['sites']
    boxes = json.loads((photos.PROJECT/'Data'/'monthly-signals-2026-12-22.json').read_text())['frames']
    result = dict(close={}, wide={})
    for sid in ('village', 'mall', 'como', 'naya', 'frond'):
        find = finder([{k: v['rows'] for k, v in zooms[sid].items()}])
        if not closeups({sid: (photos.OTHERS[sid], frames[sid])}, find):
            raise SystemExit('Some tiles did not arrive. Run it again.')
        result['close'][sid] = frames[sid]['close']
        result['wide'][sid] = overview(sid, boxes[sid]['bbox'], frames[sid]['dates'], find)
        print(sid, frames[sid]['close'], len(result['wide'][sid]['dates']))
    STUDY.write_text(json.dumps(result, separators=(',', ':')), encoding='utf-8')


if __name__ == '__main__':
    main()
