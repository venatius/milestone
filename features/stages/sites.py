"""Read the projects, photo dates, outlines and monthly signals that the pipeline saved. Standard library only."""
import json, re
from pathlib import Path

import settings as cfg

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PROJECT_LIST = HERE/'projects.json'
DATE_FIXES = HERE/'date-corrections.json'   # photos whose capture date at the plot, on Esri's site, differs from the area files


def read(path): return json.loads(Path(path).read_text(encoding='utf-8'))


def write(path, value): Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=1)+'\n', encoding='utf-8', newline='\n')


def outlines(data=PROJECT/'Data'):
    return {r['number']: r for r in read(Path(data)/'feature-outlines.json')['projects']}


def scenes(months, values, taken):
    """[(scene date, satellite, values)] in date order. A month with no scene or no valid measurement is left out, never filled in."""
    return sorted((taken[m]['date'], taken[m]['scene'][:3], v) for m, v in zip(months, values) if v is not None and None not in v and m in taken)


def date_fixes():
    """{(project number, release): the right capture date}"""
    return {(r['number'], r['release']): r['photo_date'] for r in read(DATE_FIXES)}


def photos(frames, fixed=None):
    """fixed: {release: the right capture date}. Photos new enough to have radar before them, by capture date. One with an unknown date is kept and says None."""
    frames = [dict(d, date=(fixed or {}).get(d['release'], d.get('date'))) for d in frames]
    kept = [dict(photo_date=d.get('date') or None, release=d['release'], url=d['url']) for d in frames if not d.get('date') or d['date'] >= cfg.FIRST_PHOTO]
    return sorted(kept, key=lambda d: d['photo_date'] or d['release'])


def load(data=PROJECT/'Data'):
    """{DLD project number: site} for every project in the area files. radar and optical are empty when a project has no confirmed location."""
    out, fixes = {}, date_fixes()
    for file in sorted(Path(data).glob('community-*.json')):
        area = read(file); taken = area['scenes'].get(area['slug'], {})
        for p in area['projects']:
            s = area['signals'].get(p['id']) or dict(radius=None, radar=[], optical=[])
            frames = (area['photos']['sites'].get(p['id']) or dict(dates=[]))['dates']
            out[p['number']] = dict(number=p['number'], name=p['name'], area=area['name'], kind=p['kind'], point=p['point'], match=p['match'],
                                    status=p['status'], start=p['start'],   # used by choose.py only, never by the labelling page or the model
                                    radius=s['radius'], photos=photos(frames, {release: date for (n, release), date in fixes.items() if n == p['number']}),
                                    radar=scenes(area['months'], s['radar'], taken.get('s1', {})), optical=scenes(area['months'], s['optical'], taken.get('s2', {})))
    return out


def centre(url):
    """The point an Esri link opens on, as [longitude, latitude]."""
    m = re.search(r'mapCenter=(-?[\d.]+)(?:%2C|,)(-?[\d.]+)', url)
    return [float(m[1]), float(m[2])] if m else None
