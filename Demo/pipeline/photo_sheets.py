"""Step 5: dated sharp photos of every project, and the sheet a person looks at."""
import concurrent.futures as cf
import json
import threading
import time

import requests
from PIL import Image, ImageDraw

import fetch_site_frames as photos
import fetch_closeups as closer
import photo_strips as strips
from safe_files import save

from . import common

RELEASES = 'https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json'
_local = threading.local()


def ask_esri(job):
    key, layer, (x, y) = job
    if not hasattr(_local, 's'):
        _local.s = requests.Session()
    p = dict(geometry=f'{x},{y}', geometryType='esriGeometryPoint', sr=4326, layers='all', tolerance=0, returnGeometry='false', f='json',
             mapExtent=f'{x-.015},{y-.015},{x+.015},{y+.015}', imageDisplay='512,512,96')
    for _ in range(3):
        try:
            with photos.GATE:
                answer = _local.s.get(layer+'/identify', params=p, timeout=40)
            found = [h['attributes'] for h in answer.json()['results']]
            return key, (x, y), [(a['SRC_DATE'], int(a['MinMapLevel']), int(a['MaxMapLevel']), a.get('NICE_DESC'), a.get('SRC_RES'),
                                  a.get('SRC_DESC')) for a in found if len(a.get('SRC_DATE') or '') == 8]
        except (requests.RequestException, KeyError, ValueError):
            time.sleep(1)
    return key, (x, y), None


def esri_releases(cache):
    """The list of Esri's dated releases, read once for all areas."""
    saved = cache/'wayback-releases.json'
    try:
        releases = requests.get(RELEASES, timeout=30).json()
        save(saved, releases)
    except (requests.RequestException, ValueError):
        file = saved if saved.exists() else sorted(common.DATA.glob('esri-fresh-config-*.json'))[-1]
        releases = json.loads(file.read_text(encoding='utf-8-sig'))
    return releases


def fetch_photos(run, com, sites, kinds, box, cache, releases):
    run.step(f"5. Photos: {com['name']}")
    pts = [v[1:3] for v in sites.values()]
    mid = [sorted(p[i] for p in pts)[len(pts)//2] for i in (0, 1)]
    spots = {'middle': tuple(mid)}
    for name, k in (('west', lambda p: p[0]), ('east', lambda p: -p[0]), ('south', lambda p: p[1]), ('north', lambda p: -p[1])):
        spots[name] = tuple(min(pts, key=k))
    index_file = cache/f"wayback-{com['slug']}.json"
    index = json.loads(index_file.read_text()) if index_file.exists() else {}
    for name in spots:   # keep the first sampling points, so saved answers stay usable when one project changes
        at = index.get(name, {}).get('at')
        if at and box[0] <= at[0] <= box[2] and box[1] <= at[1] <= box[3]:
            spots[name] = tuple(at)
    def fill(name, keys, again=5):
        todo = [(k, releases[k]['metadataLayerUrl'], spots[name]) for k in keys if k not in index.get(name, {}).get('rows', {})
                or index[name]['at'] != list(spots[name])]
        if index.get(name, {}).get('at') != list(spots[name]):
            index[name] = dict(at=list(spots[name]), rows={})
        with cf.ThreadPoolExecutor(8) as pool:
            for i, (key, _, rows) in enumerate(pool.map(ask_esri, todo)):
                if rows is not None:
                    index[name]['rows'][key] = rows
                if i % 20 == 19:   # keep what has arrived, in case the run is interrupted
                    save(index_file, index)
        save(index_file, index)
        if again and any(k not in index[name]['rows'] for k in keys):
            time.sleep(10)   # Esri drops some answers when busy. Only the missing ones are asked again
            fill(name, keys, again-1)
    fill('middle', releases)
    release = lambda k: releases[k]['itemTitle'][-11:-1]
    slug = com['slug']
    zooms = {slug: {k: dict(release=release(k), rows=r) for k, r in index['middle']['rows'].items()}}
    photos.setup(cache/'tiles', 3600, releases, zooms)
    run.check('photos', 'Esri dates were read for nearly every release', len(zooms[slug]) >= .97*len(releases),
              f'{len(zooms[slug])} of {len(releases)}')
    # One date is only used if the edges of the community show the same capture date as the middle.
    used = {d['key'] for z in (17, 18) for d in photos.merged(slug, z)}
    for name in ('west', 'east', 'south', 'north'):
        fill(name, used)
    dates = lambda name, k, z: {r[0] for r in index[name]['rows'].get(k, []) if r[1] <= z <= r[2]}
    mixed = {(k, z) for k in used for z in (17, 18) if any(dates('middle', k, z) != dates(n, k, z)
                                                           for n in ('west', 'east', 'south', 'north'))}
    for k, z in mixed:
        zooms[slug][k]['rows'] = [r for r in zooms[slug][k]['rows'] if not r[1] <= z <= r[2]] if (k, 35-z) in mixed else \
                                 [[r[0], max(r[1], 18) if z == 17 else r[1], min(r[2], 17) if z == 18 else r[2], *r[3:]]
                                  for r in zooms[slug][k]['rows']]
    left = len(photos.merged(slug, 18))
    run.check('photos', 'Capture dates match across the community', not mixed,
              f'{len(mixed)} release and zoom pairs dropped, {left} dates left', stop=False)
    run.check('photos', 'At least three dated captures remain', left >= 3, left)
    plan = [(k, slug, v[1:3], 17 if kinds[k] == 'Community' else 18) for k, v in sites.items()]
    result = photos.sheets(plan, slug, box, f'ms-thumbs-{slug}.jpg')
    run.check('photos', 'Every image tile was downloaded', bool(result))
    craft = {(k, r[0]): r[5] for k, x in index['middle']['rows'].items() for r in x if len(r) > 5}
    keyed = {release(k): k for k in releases}
    for f in result['sites'].values():
        for d in f['dates']:
            d['satellite'] = craft.get((keyed[d['release']], d['date'].replace('-', ''))) or ''
    result = json.loads(json.dumps(result))
    find = closer.finder([index[n]['rows'] for n in ('middle', 'west', 'east', 'south', 'north')])
    photos.setup(cache/'tiles', 3600, releases, zooms)   # a fresh time limit for the closer tiles
    near = {k: (sites[k][1:3], f) for k, f in result['sites'].items()}
    run.check('photos', 'Every closer tile was downloaded', closer.closeups(near, find))
    days = {d['date']: d for f in result['sites'].values() for d in f['dates']}
    result['wide'] = closer.overview(slug, box, [days[d] for d in sorted(days)], find)
    run.check('photos', 'The area has at least three sharp overview photos', bool(result['wide']) and len(result['wide']['dates']) >= 3,
              len((result['wide'] or {}).get('dates', [])), stop=False)
    # One release is stitched from strips taken on different days, so each photo gets the date Esri lists at its own project.
    points = {k: v[1:3] for k, v in sites.items()}
    big = [*((result['wide'] or {}).get('dates', [])), *result['maps'].values()]
    used = {strips.key_zoom(d['url'])[0] for f in result['sites'].values() for d in f['dates']}
    for d in result['maps'].values():
        d['key'] = keyed[d['release']]
    shapes = strips.fetch(slug, list(points.values()), used | {d['key'] for d in big}, releases, cache)
    lost = sorted(k for k, s in shapes.items() if s is None)
    run.check('photos', 'Esri gave the shapes of every photo strip', not lost, lost[:5] or f'{len(shapes)} releases', stop=False)
    changes, unclear = strips.correct(result['sites'], points, shapes)
    run.check('photos', 'Every photo has one Esri date at its project', not unclear,
              f'{len(changes)} dates set from the project\'s own strip, {len(unclear)} unclear', stop=False)
    for d in big:
        d['also'] = strips.others(shapes[d.pop('key')], points.values(), d['date'])
    few = [k for k, f in result['sites'].items() if len(f['dates']) < 3]
    run.check('photos', 'Every project has at least three captures', not few, few[:5] or '', stop=False)
    late = [k for k, f in result['sites'].items() if [d['date'] for d in f['dates']] != sorted({d['date'] for d in f['dates']})
            or any(d['date'] > d['release'] for d in f['dates'])]
    run.check('photos', 'Photo dates are in order and never after their release', not late, late[:5] or '')
    return result


def look_sheet(com, recs, pics):
    """The newest photo of every placed project with its measured circle, for one quick look by a person."""
    placed = [p for p in recs if p['point']]
    across, cell = 7, 230
    sheet = Image.new('RGB', (across*cell, -(-len(placed)//across)*(cell+22)), 'white')
    pen = ImageDraw.Draw(sheet)
    for i, p in enumerate(placed):
        f = pics['sites'][p['id']]
        n = len(f['dates'])-1
        with Image.open(photos.SAT/f['file']) as all_dates:
            x, y = n % f['columns']*512, n//f['columns']*512
            photo = all_dates.crop((x+106, y+106, x+406, y+406)).resize((225, 225))
        r = (120 if p['kind'] == 'Community' else 30)/f['span']*512*.75
        ImageDraw.Draw(photo).ellipse((112-r, 112-r, 112+r, 112+r), outline='yellow', width=2)
        x, y = i % across*cell, i//across*(cell+22)
        sheet.paste(photo, (x, y+18))
        pen.text((x+2, y+3), f"{p['number']} {p['name'][:20]} {p['status'][:6].lower()} {p['percent'] or 0:.0f}%", fill='black')
    path = common.SAT/f"review-{com['slug']}.jpg"
    sheet.save(path, quality=88)
    return path
