"""The project records the site shows, made from the DLD file, the positions and the reviews."""
import collections
import re

import locate_projects as locator
from safe_files import save

from . import intake, locate
from .common import compact

def title(name):
    if not name.isupper() and not name.islower():
        return re.sub(r'\s+', ' ', name)
    small = {'BY', 'AT', 'THE', 'OF', 'AND'}
    return ' '.join(w.lower() if i and w in small else w if re.fullmatch(r'[IVX]+|[A-Z]*\d+[A-Z\d]*', w) else w.capitalize() for i,
                    w in enumerate(name.upper().split()))


def basics(r, x):
    """Display name and type from the registry row and the buildings export."""
    readable = [n for n in x['names'] if re.search(r'\w', n)] or [n for n in (r['name_en'], r['name_ar']) if re.search(r'\w', n or '')]
    name = title(re.sub(r'\s+', ' ', readable[0] if readable else f"Project {r['number']}").strip())
    if 'Villa' in x['types'] or r['villas'] > 0:
        kind = 'Community' if max(r['villas'], len(x['plots'])) >= 100 else 'Villas and townhouses'
    else:
        kind = 'Hotel apartments' if re.search('hotel', name+' '+r['description'], re.I) else 'Apartments'
    return name, kind


SAME_PLACE = {'Palm Jabal Ali': 'Palm Jebel Ali'}   # the site already uses this spelling


def dubai_list(db, extra, ids, taken, folder):
    """Every project in the registry, small enough to send with the page, plus what changed between exports."""
    lists = dict(place=[], area=[], developer=[], escrow=[])
    def ref(kind, value):
        if value not in lists[kind]:
            lists[kind].append(value)
        return lists[kind].index(value)
    rows = []
    for r in db.execute('select * from projects where taken=? order by number', (taken,)):
        x = extra.get(r['project_id'] or ids.get(r['number'], ''), intake.EMPTY)
        name, kind = basics(r, x)
        place = SAME_PLACE.get(r['master'], title(r['master'])) if r['master'] else r['area']
        rows.append([
            r['number'], name, r['name_ar'], kind, r['status'], r['percent'], r['start'], r['due'], r['completed'], r['units'], r['villas'],
            ref('place', place), ref('area', r['area']), ref('developer', r['developer']), ref('escrow', r['escrow']),
            (x['floors'] or [None])[0], str(x['plots'][0]) if len(x['plots']) == 1 else None,
            re.sub(r'\s+', ' ', r['description'])[:400], r['seen'] or taken])
    changes = collections.defaultdict(list)
    for c in db.execute("""select * from changes where field in ('new project', 'status', 'percent', 'start', 'due', 'completed')
                           order by taken desc"""):
        changes[c['number']].append([c['previous'], c['taken'], c['field'], c['old'], c['new']])
    data = dict(snapshot=taken, rows=rows, changes=changes, **lists)
    save(folder/'dubai-registry.json', compact(data))
    return len(rows)


RECHECK = "This location is approximate. The point falls inside another project's outline, so we are checking it again."
EVIDENCE = {'O': 'named in OpenStreetMap', 'F': 'point published on a project page', 'R': 'registry plot order',
            'I': 'checked against dated images'}
HOW = {
    'verified': 'Matched automatically. Two independent sources agree.',
    'plots': 'Matched automatically. One published point, supported by the DLD plot order.',
    'person': 'Reviewed by hand.',
    'sources': 'Found by reading public pages. At least two sources agree.',
    'photos': 'One published point, and dated photos of it fit the registry dates.',
}


def flags(r, taken):
    """What a reader should know about this DLD record. An end date is judged on the record's own date, not on today's file."""
    out = []
    if r['status'] == 'ACTIVE' and r['due'] and r['due'] < (r['seen'] or taken):
        out.append(f'The registry end date passed before the {taken[:4]} snapshot, while the project was still active.')
    if r['status'] == 'FINISHED' and r['percent'] is not None and r['percent'] < 99.5:
        out.append('The registry marks this project finished but reports less than 100% progress. Both values are shown as supplied.')
    return out


def sources(p, found):
    """Links to the pages that gave this position."""
    if p['level'] == 'sources':
        return [['Position source: '+u.split('/')[2].removeprefix('www.'), u] for u in found['sources']]
    if p['level'] == 'review':
        return []
    osm = [['OpenStreetMap object', locator_link(p['osm'])]] if p['osm'] else []
    return osm+([['Project page (fam Properties)', f"{locator.FAM}buildings/{p['fam']}"]] if p['fam'] else [])


def by_hand(k):
    """The details of a project a person checked before the pipeline existed. DLD's own values are not among them."""
    out = {f: k[f] for f in ('name', 'kind', 'developer', 'floors', 'plotArea', 'plotCode', 'parcel', 'match')}
    out['links'] = [x for x in (['OpenStreetMap object', k['osm']], ['Project page (fam Properties)', k['listing']]) if x[1]]
    ev = [EVIDENCE[c] for c in k['evidence']]
    if k['point']:
        said = ', '.join(ev[:-1])+' and '+ev[-1] if len(ev) > 1 else ev[0]
        how = 'Matched using' if k['match'] == 'good' else 'Approximate, from'
        out['positionText'] = f'{how} {said}. This is a point, not a plot boundary.'
    else:
        out['positionText'] = 'Not confirmed.'
    return out


def records(com, rows, extra, pos, taken):
    known, more = locate.reviewed(com), locate.researched()
    crossed = locate.in_others_outline({n: (p['lon'], p['lat']) for n, p in pos.items() if p['level'] != 'review'})
    out = []
    for r in rows:
        n, x, p = r['number'], extra.get(r['project_id'], intake.EMPTY), pos[r['number']]
        ok = p['level'] != 'review'
        name, kind = basics(r, x)
        text = HOW[p['level']]+' This is a point, not a plot boundary.' if ok else 'Waiting for a position check. '+p['reason']
        record = dict(
            id=f"{com['prefix']}-{n}", number=n, name=name, arabic=r['name_ar'], kind=kind,
            status=r['status'], percent=r['percent'], start=r['start'], due=r['due'], completed=r['completed'],
            units=r['units'], villas=r['villas'], description=r['description'], escrow=r['escrow'], developerRecord=r['developer'],
            developer=p['developer'] if ok else None, floors=(x['floors'] or [None])[0],
            parcel=str(x['plots'][0]) if len(x['plots']) == 1 else None, snap=r['seen'] or taken,
            point=[p['lon'], p['lat']] if ok else None, match='good' if ok else 'unconfirmed', positionText=text,
            area=com['name'], flags=flags(r, taken), links=sources(p, more.get(n)),
            official=next((name for name in [*x['names'], r['name_en']] if name), ''))
        if n in known:
            record.update(by_hand(known[n]))
            record['flags'] = ([known[n]['note']] if known[n]['note'] else [])+record['flags']
        if n in crossed:
            record.update(match='approximate', positionText=RECHECK)
        out.append(record)
    return out


def locator_link(ref):
    return 'https://www.openstreetmap.org/'+ref
