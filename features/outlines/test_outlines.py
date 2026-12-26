import json, unittest
from make import FILE, SHAPES, area, check, record

SQUARE = [dict(lon=x, lat=y) for x, y in ((55.0, 25.0), (55.001, 25.0), (55.001, 25.001), (55.0, 25.001), (55.0, 25.0))]
WAY = dict(id=1, geometry=SQUARE, tags=dict(name='A'), timestamp='2026-01-01T00:00:00Z')


def inside(point, ring):
    hit = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        if (y1 > point[1]) != (y2 > point[1]) and point[0] < (x2-x1)*(point[1]-y1)/(y2-y1)+x1: hit = not hit
    return hit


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

    def test_every_saved_outline_surrounds_its_project(self):
        points = {p['number']: p['point'] for f in FILE.parent.glob('community-*.json') for p in json.loads(f.read_text(encoding='utf-8'))['projects']}
        saved = json.loads(FILE.read_text(encoding='utf-8'))['projects']
        self.assertEqual({r['number'] for r in saved}, set(SHAPES))
        for r in saved:
            with self.subTest(r['number']): self.assertTrue(inside(points[r['number']], r['shape']))


if __name__ == '__main__': unittest.main()
