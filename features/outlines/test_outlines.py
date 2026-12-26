import json, math, unittest
from make import FILE, SHAPES, TRACED, area, check, record

SQUARE = [dict(lon=x, lat=y) for x, y in ((55.0, 25.0), (55.001, 25.0), (55.001, 25.001), (55.0, 25.001), (55.0, 25.0))]
WAY = dict(id=1, geometry=SQUARE, tags=dict(name='A'), timestamp='2026-01-01T00:00:00Z')


def inside(point, ring):
    hit = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        if (y1 > point[1]) != (y2 > point[1]) and point[0] < (x2-x1)*(point[1]-y1)/(y2-y1)+x1: hit = not hit
    return hit


def metres_away(point, ring):
    """0 inside the shape, else the distance to its nearest edge."""
    if inside(point, ring): return 0
    east = 111320*math.cos(math.radians(point[1])); xy = [((x-point[0])*east, (y-point[1])*110850) for x, y in ring]; best = 1e9
    for (ax, ay), (bx, by) in zip(xy, xy[1:]):
        dx, dy = bx-ax, by-ay; t = max(0, min(1, -(ax*dx+ay*dy)/((dx*dx+dy*dy) or 1))); best = min(best, math.hypot(ax+t*dx, ay+t*dy))
    return best


class Outlines(unittest.TestCase):
    def test_area_of_a_known_square(self):
        self.assertAlmostEqual(area([[p['lon'], p['lat']] for p in SQUARE]), 100.89*110.85, delta=20)

    def test_an_open_shape_stops(self):
        with self.assertRaises(SystemExit): record(1, dict(WAY, geometry=SQUARE[:-1]))

    def test_a_check_is_kept_only_while_the_shape_is_the_same(self):
        old = record(1, WAY); self.assertIsNone(old['checked_by'])
        check([old], 'Someone', [1], '2026-12-26')
        self.assertEqual(record(1, WAY, old)['checked_by'], 'Someone')
        moved = [dict(p, lon=p['lon']+.0001) for p in SQUARE]
        self.assertIsNone(record(1, dict(WAY, geometry=moved), old)['checked_by'])

    def test_a_check_on_an_unknown_project_stops(self):
        with self.assertRaises(SystemExit): check([record(1, WAY)], 'Someone', [2], '2026-12-26')

    def test_every_saved_outline_fits_its_project(self):
        projects = {p['number']: p for f in FILE.parent.glob('community-*.json') for p in json.loads(f.read_text(encoding='utf-8'))['projects']}
        saved = json.loads(FILE.read_text(encoding='utf-8'))['projects']
        self.assertEqual(sorted(r['number'] for r in saved), sorted([*SHAPES, *(t['number'] for t in json.loads(TRACED.read_text(encoding='utf-8')))]))
        for r in saved:
            with self.subTest(r['number']):
                self.assertLess(metres_away(projects[r['number']]['point'], r['shape']), 25)
                self.assertGreater(r['area_m2'], 500)

    def test_no_outline_sits_on_the_middle_of_another(self):
        saved = json.loads(FILE.read_text(encoding='utf-8'))['projects']
        middle = {r['number']: [sum(p[k] for p in r['shape'][:-1])/(len(r['shape'])-1) for k in (0, 1)] for r in saved}
        for a in saved:
            for b in saved:
                if a is not b: self.assertFalse(inside(middle[b['number']], a['shape']), (a['number'], b['number']))


if __name__ == '__main__': unittest.main()
