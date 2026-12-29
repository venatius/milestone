"""Project outlines: write the shape of each chosen project into Data/feature-outlines.json. Shapes come from OpenStreetMap or from traced.json.

    python -X utf8 features/outlines/make.py                              refresh the shapes
    python -X utf8 features/outlines/make.py --checked Rayyan 1370 1699   record who checked which projects

Only record a check that the named person really made. If a shape changes later, its check is removed.
"""
import argparse, datetime, json, math
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
FILE = PROJECT/'Data'/'feature-outlines.json'
TRACED = Path(__file__).with_name('traced.json')   # shapes traced from a dated satellite photo, for projects nobody has mapped yet
# DLD project number: OpenStreetMap way. Each was compared with a satellite photo from October or November 2025 before it was added.
SHAPES = {
    # Al Furjan
    1370: 498373909, 1509: 921431449, 1510: 921431450, 1511: 921431454, 1512: 921431452, 1513: 921431453,
    1534: 509407454, 1569: 921431447, 1572: 921433714, 1573: 921433713, 1574: 921433712, 1699: 921111594,
    1711: 1058610642, 1737: 921433716, 1738: 921433715, 1739: 921433711, 1749: 921111593, 1762: 921472022,
    1763: 921472028, 1783: 921111595, 1789: 921113426, 1810: 921113427, 1814: 921113429, 1822: 921113428,
    1858: 921472025, 1918: 921472024, 1985: 921472020, 2078: 921113433, 2209: 1058610639, 2276: 1353182632,
    2376: 1353185092, 2427: 1070310535, 2431: 921128597, 2491: 1147835615, 2497: 1200969812, 2546: 921790215,
    2624: 1585900745, 2748: 1353327897, 2749: 1353327898, 2936: 1058516180, 3511: 1471619861,
    # Arjan
    181: 359677330, 335: 309091420, 474: 359677599, 638: 309091416, 639: 309091413, 1442: 309091434,
    1443: 309091408, 1691: 700386487, 1715: 700386484, 2044: 1075265017, 2154: 1075265016, 2173: 723237270,
    2219: 1083776010, 2280: 1492079521, 2313: 1492079524, 2416: 1448277870, 2446: 1448277869, 2566: 1492079522,
    2651: 1491454426, 2814: 1491454428,
    # Business Bay
    19: 409868298, 20: 532828992, 22: 813143608, 41: 532853098, 44: 399903744, 45: 399875463,
    46: 399874968, 51: 399898407, 52: 532853110, 53: 1329306859, 56: 532853103, 57: 1329306856,
    60: 532853107, 84: 399875564, 127: 399874815, 159: 532833841, 184: 532853104, 192: 1076132540,
    219: 399875015, 220: 399874648, 266: 1126676548, 274: 406445085, 316: 260461301, 349: 1526438741,
    416: 532853117, 421: 532829000, 429: 1529347726, 443: 341046659, 444: 1528194350, 449: 1110706015,
    467: 484397156, 480: 1076132531, 485: 399903682, 487: 406445080, 488: 525212029, 490: 399874655,
    503: 532853119, 516: 532853111, 523: 532829009, 589: 399874328, 612: 1529347732, 629: 1076132543,
    630: 1076132536, 1071: 532853112, 1173: 1109717449, 1174: 406445073, 1175: 399875079, 1176: 399867245,
    1177: 723560004, 1178: 532853121, 1280: 382101883, 1345: 532829006, 1371: 799091692, 1379: 409858346,
    1483: 409272968, 1506: 409272973, 1518: 972241673, 1545: 409272977, 1546: 409272971, 1656: 1075959486,
    1665: 1146969101, 1680: 1526166178, 1685: 1490906297, 1750: 892540609, 1786: 1328787240, 1868: 1075959477,
    1886: 525130249, 1889: 1076132551, 1891: 409858343, 1913: 1109717451, 2007: 1526438745, 2014: 1075959492,
    2018: 409858344, 2087: 532853106, 2155: 1329005885, 2208: 1115973490, 2214: 399900595, 2270: 1115973491,
    2284: 1145554034, 2302: 406445076, 2318: 1478520269, 2344: 1494150400, 2366: 1109717448, 2372: 1494150406,
    2402: 1494150419, 2436: 1527622188, 2460: 1526417641, 2461: 1494150398, 2480: 1494150427, 2547: 1528707146,
    2602: 1528974544, 2611: 1541271831, 2615: 1528974545, 2616: 1527242510, 2621: 1529316673, 2625: 1528974543,
    2643: 1124400925, 2654: 1527435325, 2656: 1496576973, 2727: 1535497431, 2815: 1529540614, 2832: 1533758095,
    2876: 1540030616, 2885: 1530057091, 2929: 1527242507, 2966: 1527435322, 3030: 1534273213, 3041: 1530057093,
    3052: 1529316689, 3107: 1527304287, 3125: 1526438746, 3220: 1527936221, 3349: 1527435331, 3467: 1527936223,
    3504: 1529316685, 3659: 409272969, 3758: 1526438748, 3777: 1526438751, 4071: 406445077, 4090: 1526438749,
    4137: 1527118701, 4227: 1527118700, 4253: 1533862958, 4312: 1526438752,
    # Dubai Creek Harbour, Jaddaf Waterfront, Jumeirah Garden City, Jumeirah Village Triangle, Majan
    2472: 1591210814, 2991: 1571554227, 1492: 483146953, 2188: 1490454305,
    124: 386161430, 210: 434356306, 506: 483146951, 624: 386161424, 835: 360080840, 871: 723231349, 1123: 321101517, 1592: 1074999541, 1658: 723549623, 1663: 498085696,
    1694: 761730023, 1706: 541556471, 1710: 498085698, 1772: 694280365, 1774: 1150047095, 1782: 723231245, 1818: 541342450, 1847: 532481716, 1848: 723231299, 1850:
    541342452, 1921: 541342444, 1983: 570444830, 2021: 723231313, 2083: 570444833, 2128: 662003493, 2307: 1073596118, 2312: 1137540640, 2334: 1353409283, 2385:
    1353408955, 2528: 1571554226, 2697: 761730025, 2860: 1352489008,
}


def area(shape):
    """Square metres inside a shape. Good enough for one building: it treats the ground as flat."""
    lon0, lat0 = shape[0]
    east = 111320*math.cos(math.radians(lat0))
    xy = [((x-lon0)*east, (y-lat0)*110850) for x, y in shape]
    return round(abs(sum(x1*y2-x2*y1 for (x1, y1), (x2, y2) in zip(xy, xy[1:])))/2)


def fetch(ways):
    import requests
    r = requests.post('https://overpass-api.de/api/interpreter', data={'data': f"[out:json][timeout:60];way(id:{','.join(map(str, ways))});out tags geom meta;"},
                      headers={'User-Agent': 'student-map-pipeline/1.0'}, timeout=90)
    r.raise_for_status()
    answer = r.json()
    if 'remark' in answer: raise SystemExit(f"OpenStreetMap gave only part of the map: {answer['remark']}")
    return {w['id']: w for w in answer['elements']}


def record(number, way, old=None):
    return finish(number, [[round(p['lon'], 6), round(p['lat'], 6)] for p in way['geometry']], old, method='OpenStreetMap', drawn_by='OpenStreetMap contributors',
                  source=f"https://www.openstreetmap.org/way/{way['id']}", source_name=way.get('tags', {}).get('name:en') or way.get('tags', {}).get('name'), source_date=way['timestamp'][:10])


def traced(t, old=None):
    return finish(t['number'], t['shape'], old, method='traced', drawn_by='Team Origin, traced from an Esri satellite photo', source=t['photo'], source_name=None, source_date=t['photo_date'], certain=t['certain'])


def finish(number, shape, old, **origin):
    if len(shape) < 4 or shape[0] != shape[-1]: raise SystemExit(f'Project {number}: the shape is not closed')
    same = bool(old) and old['shape'] == shape
    return dict(number=number, shape=shape, area_m2=area(shape), **origin, checked_by=old['checked_by'] if same else None, checked_on=old['checked_on'] if same else None)


def check(records, name, numbers, today):
    """Record who looked at which outlines."""
    known = {r['number']: r for r in records}
    for n in numbers:
        if n not in known: raise SystemExit(f'Project {n} has no outline')
        known[n].update(checked_by=name, checked_on=today)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--checked', nargs='+', metavar=('NAME', 'NUMBER'), help='who checked, then the project numbers'); args = ap.parse_args()
    today = datetime.date.today().isoformat()
    saved = json.loads(FILE.read_text(encoding='utf-8')) if FILE.is_file() else dict(projects=[])
    if args.checked:
        if len(args.checked) < 2: raise SystemExit('Give the name, then at least one project number')
        records = saved['projects']; check(records, args.checked[0], map(int, args.checked[1:]), today)
    else:
        old, ways = {r['number']: r for r in saved['projects']}, fetch(SHAPES.values())
        missing = [n for n, w in SHAPES.items() if w not in ways]
        if missing: raise SystemExit(f'OpenStreetMap no longer has the shape for {missing}')
        records = [record(n, ways[w], old.get(n)) for n, w in SHAPES.items()]+[traced(t, old.get(t['number'])) for t in json.loads(TRACED.read_text(encoding='utf-8'))]
        records.sort(key=lambda r: r['number'])
        if len({r['number'] for r in records}) != len(records): raise SystemExit('A project has two outlines')
    out = dict(made_on=today, made_by='features/outlines', licence='Shapes marked OpenStreetMap are © OpenStreetMap contributors, under the Open Database Licence (ODbL). https://www.openstreetmap.org/copyright', projects=records)
    part = FILE.with_suffix('.part'); part.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8'); part.replace(FILE)   # never half a file
    print(len(records), 'outlines saved,', sum(bool(r['checked_by']) for r in records), 'checked by a person')


if __name__ == '__main__': main()
