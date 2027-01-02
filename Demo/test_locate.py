"""Checks on project positions: a wrong place is held for a person, and a person's look covers only what they could see.

    python -X utf8 Demo/test_locate.py
Uses made-up projects and saved answers in a temporary folder. It needs no database and no internet.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import locate_projects as locator
from pipeline import checks, common, intake, locate

HAVE = common.DB.is_file() and (Path.home()/'.milestone-cache').is_dir()   # both stay on the team's own computers


class Gate(unittest.TestCase):
    """A person's look may cover only what that person could see."""
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.db = intake.database(Path(self.box.name)/'t.db')
        with self.db as db:
            db.execute("insert into snapshots values('2026-01-01','a.csv',4,'')")
            for n, area in ((1, 'One'), (2, 'One'), (3, 'Two')):
                db.execute("insert into projects(number,master,taken) values(?,?,'2026-01-01')", (n, area))
                db.execute("insert into positions(number,lon,lat,level) values(?,55.2,25.1,'plots')", (n,))

    def tearDown(self):
        self.db.close()
        self.box.cleanup()

    def test_a_blank_community_uses_the_registry_area(self):
        with self.db as db:
            for n, master, area in ((11, '', 'Business Bay'), (12, None, 'Business Bay'), (13, 'Other', 'Business Bay'), (14, 'Business Bay', 'Elsewhere')):
                db.execute("insert into projects(number,master,area,taken) values(?,?,?,'2026-01-01')", (n, master, area))
        got = self.db.execute(f"select number from projects p where {locate.COMMUNITY}='Business Bay' order by number").fetchall()
        self.assertEqual([r[0] for r in got], [11, 12, 14])

    def looked(self):
        return [r[0] for r in self.db.execute('select number from positions where looked is not null order by number')]

    def sheet(self, slug, *numbers, photo=True):
        """The saved photo sheet of an area, as a run leaves it."""
        sites = {f'x-{n}': {'close': {'file': 'a.jpg'}} for n in numbers} if photo else {}
        data = {'projects': [{'id': f'x-{n}', 'number': n, 'point': [55.2, 25.1]} for n in numbers], 'photos': {'sites': sites}}
        (Path(self.box.name)/f'community-{slug}.json').write_text(json.dumps(data), encoding='utf-8')
        (Path(self.box.name)/'images').mkdir(exist_ok=True)
        (Path(self.box.name)/'images'/'a.jpg').write_bytes(b'x')

    def look(self, slug='one'):
        checks.approve(self.db, checks.shown_places(self.box.name, slug))

    def test_a_look_at_one_area_leaves_the_others_waiting(self):
        self.sheet('one', 1, 2)
        self.sheet('two', 3)
        self.look()
        self.assertEqual(self.looked(), [1, 2])

    def test_nothing_is_approved_without_a_photo(self):
        self.look()
        self.sheet('one', 1, 2, photo=False)
        self.look()
        self.assertEqual(self.looked(), [])

    def test_a_location_that_moved_after_its_photo_still_waits(self):
        self.sheet('one', 1, 2)
        self.db.execute('update positions set lat=25.103 where number=2')
        self.look()
        self.assertEqual(self.looked(), [1])

    def test_a_deleted_photo_does_not_count(self):
        self.sheet('one', 1, 2)
        (Path(self.box.name)/'images'/'a.jpg').unlink()
        self.look()
        self.assertEqual(self.looked(), [])

    def test_the_code_changes_with_any_point(self):
        code = checks.sheet_code({1: (55.2, 25.1), 2: (55.3, 25.1)})
        self.assertEqual(code, checks.sheet_code({2: (55.3, 25.1), 1: (55.2, 25.1)}))
        self.assertNotEqual(code, checks.sheet_code({1: (55.2, 25.10001), 2: (55.3, 25.1)}))
        self.assertNotEqual(code, checks.sheet_code({1: (55.2, 25.1)}))

    def test_a_location_missing_from_the_sheet_still_waits(self):
        self.sheet('one', 1)
        self.look()
        self.assertEqual(self.looked(), [1])

    def test_small_moves_do_not_add_up(self):
        self.db.execute("update positions set looked='2026-01-01', decided_by='auto' where number=1")
        was, seen = locator.locate, []
        try:
            for step, level in ((1, 'plots'), (1.2, 'review'), (2, 'plots')):   # 11, 13, then 22 m from the point a person saw
                spot = lambda n: [55.2, 25.1+.0001*step] if n == 1 else [55.2+n/1000, 25.1]
                locator.locate = lambda *a: ({n: dict(point=spot(n), level=level if n == 1 else 'plots', reason='', fam='', osm='', developer='') for n in range(1, 8)}, None)
                pos, _ = locate.place(common.Run(), self.db, dict(name='One', slug='one'), [{}]*7, Path(self.box.name))
                seen.append((pos[1]['lat'], bool(pos[1]['looked'])))
        finally:
            locator.locate = was
        self.assertEqual(seen, [(25.1, True), (25.1, True), (25.1002, False)])

    def test_a_researched_point_fills_a_gap_but_still_needs_a_look(self):
        was = locator.locate, common.DATA
        common.DATA = Path(self.box.name)
        spots = [dict(number=n, lon=55.21, lat=25.11, sources=['https://www.a.example/x', 'https://b.example/y']) for n in (1, 2, 3)]+[dict(number=4, lon=55.21, lat=25.11, sources=['https://www.a.example/x', 'https://b.example/y'], instead=True)]
        (common.DATA/'researched-positions.json').write_text(json.dumps(spots), encoding='utf-8')
        self.db.execute("update positions set level='review', decided_by='person' where number=3")
        locator.locate = lambda *a: ({n: dict(point=None if n in (1, 3) else [55.2+n/1000, 25.1], level='review' if n in (1, 3) else 'plots', reason='No source', fam='', osm='', developer='') for n in range(1, 8)}, None)
        try:
            pos, _ = locate.place(common.Run(), self.db, dict(name='One', slug='one'), [{}]*7, Path(self.box.name))
        finally:
            locator.locate, common.DATA = was
        self.assertEqual((pos[1]['level'], pos[1]['lon'], pos[1]['looked']), ('sources', 55.21, None))
        self.assertEqual(pos[2]['level'], 'plots')    # an automatic match is not replaced
        self.assertEqual((pos[4]['level'], pos[4]['looked']), ('sources', None))   # unless the researched point is marked as the better one
        self.assertEqual(pos[3]['level'], 'review')   # and neither is a person's decision


@unittest.skipUnless(HAVE, 'needs the local database and saved downloads')
class Positions(unittest.TestCase):
    def test_automatic_positions_against_the_reviewed_community(self):
        """Al Furjan was placed by hand first. Every position the matcher approves there must be close to it."""
        cache = Path.home()/'.milestone-cache'
        truth = {p['number']: p for p in json.loads((common.DATA/'al-furjan-projects-2026-12-22.json').read_text(encoding='utf-8'))}
        extra = intake.buildings_index(cache)
        db = intake.database()
        todo = [dict(number=r['number'], area=r['area'], completed=r['completed'], large=r['villas'] >= 20, names=extra.get(r['project_id'], {}).get('names', []), plots=extra.get(r['project_id'], {}).get('plots', []))
                for r in db.execute("select * from projects where master='Al Furjan' and taken='2026-11-01'")]
        db.close()
        saved = (cache/'osm-furjan.json').stat().st_mtime
        with mock.patch.object(locator.time, 'time', return_value=saved), mock.patch.object(locator.requests, 'post', side_effect=AssertionError('no internet in a test')):
            found, _ = locator.locate(todo, cache, 'osm-furjan')   # the saved answers count as fresh, so nothing is downloaded
        gaps = {n: locator.metres(d['point'], truth[n]['point']) for n, d in found.items() if d['level'] != 'review' and truth[n]['point']}
        print(f'\nAl Furjan: {len(gaps)} of {len(found)} approved, middle error {sorted(gaps.values())[len(gaps)//2]:.0f} m, largest {max(gaps.values()):.0f} m')
        self.assertGreater(len(gaps), 30)
        self.assertLess(max(gaps.values()), 100)


class Matching(unittest.TestCase):
    """Eight made-up projects about 200 metres apart. Each has a project page and an object in OpenStreetMap."""
    NAMES = ['Aspen', 'Birch', 'Cedar', 'Elmwood', 'Fernhill', 'Garnet', 'Hazel', 'Ironwood']

    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.addCleanup(self.box.cleanup)
        self.dir = Path(self.box.name)
        self.at = {n: [55.2+.002*(i % 4), 25.1+.002*(i//4)] for i, n in enumerate(self.NAMES)}
        self.osm = dict(self.at)
        self.ways = [self.way('building', self.square([55.18, 25.08+i/10000], 5)) for i in range(101)]   # enough buildings to call the area mapped
        self.done = {}
        guard = mock.patch.object(locator.requests, 'post', side_effect=AssertionError('no internet in a test'))
        guard.start()
        self.addCleanup(guard.stop)

    @staticmethod
    def square(p, metres):
        x, y = metres/100900, metres/110800
        return [(p[0]-x, p[1]-y), (p[0]+x, p[1]-y), (p[0]+x, p[1]+y), (p[0]-x, p[1]+y), (p[0]-x, p[1]-y)]

    @staticmethod
    def way(kind, line):
        return dict(tags={kind: 'yes'}, geometry=[dict(lon=x, lat=y) for x, y in line])

    def find(self):
        for part in ('projects', 'hubs', 'communities'):
            text = ''.join(f'https://famproperties.com/buildings/{n.lower()} ' for n in self.at)
            (self.dir/f'sitemap-{part}.xml').write_text(text, encoding='utf-8')
        for n, p in self.at.items():
            (self.dir/f'fam-{n.lower()}.json').write_text(json.dumps(dict(slug=n.lower(), point=p, developer='Dev', area='Area')), encoding='utf-8')
        named = [dict(type='way', id=i, center=dict(lon=p[0], lat=p[1]), tags=dict(name=n)) for i, (n, p) in enumerate(self.osm.items())]
        (self.dir/'osm-t.json').write_text(json.dumps(dict(elements=named)), encoding='utf-8')
        (self.dir/'ground-osm-t.json').write_text(json.dumps(dict(elements=self.ways)), encoding='utf-8')
        asked = [dict(number=i, names=[n], area='Area', plots=[], completed=self.done.get(n, '')) for i, n in enumerate(self.NAMES)]
        found, _ = locator.locate(asked, self.dir, 'osm-t')
        return {n: found[i] for i, n in enumerate(self.NAMES)}

    def held(self, name, word):
        found = self.find()
        self.assertEqual({n for n, d in found.items() if d['level'] == 'review'}, {name})
        self.assertIn(word, found[name]['reason'])

    def test_two_sources_that_agree_are_approved(self):
        found = self.find()
        self.assertEqual({d['level'] for d in found.values()}, {'verified'})
        self.assertEqual(found['Cedar']['point'], self.at['Cedar'])

    def test_a_point_on_a_road_is_held(self):
        x, y = self.at['Birch']
        self.ways.append(self.way('highway', [(x-.001, y+.00004), (x+.001, y+.00004)]))   # 4 metres north
        self.held('Birch', 'on a road')

    def test_a_road_beside_the_building_is_fine(self):
        x, y = self.at['Birch']
        self.ways.append(self.way('highway', [(x-.001, y+.00015), (x+.001, y+.00015)]))   # 17 metres north
        self.assertEqual(self.find()['Birch']['level'], 'verified')

    def test_a_point_in_a_park_is_held(self):
        self.ways.append(self.way('leisure', self.square(self.at['Cedar'], 40)))
        self.held('Cedar', 'park')

    def test_an_old_finished_project_needs_a_mapped_building(self):
        self.done = {'Aspen': '2015-01-01', 'Birch': '2015-01-01'}
        self.ways.append(self.way('building', self.square(self.at['Birch'], 15)))
        self.held('Aspen', 'no mapped building')

    def test_two_projects_cannot_share_a_point(self):
        self.at['Birch'] = self.osm['Birch'] = [self.at['Aspen'][0]+.00005, self.at['Aspen'][1]]   # 5 metres
        found = self.find()
        self.assertEqual({n for n, d in found.items() if d['level'] == 'review'}, {'Aspen', 'Birch'})
        self.assertEqual(found['Aspen']['reason'], 'Shares its point with project 1.')

    def test_sources_that_disagree_are_held(self):
        self.osm['Garnet'] = [self.at['Garnet'][0], self.at['Garnet'][1]+.0012]   # 133 metres
        self.held('Garnet', '133 metres apart')


class OpenStreetMap(unittest.TestCase):
    def ask(self, *texts):
        answers = [mock.Mock(ok=True, text=t) for t in texts]
        with tempfile.TemporaryDirectory() as box, mock.patch.object(locator.requests, 'post', side_effect=answers) as post:
            file = Path(box)/'a.json'
            file.write_text('{"elements":[1],"remark":"timed out"}', encoding='utf-8')   # an incomplete answer kept by an older version
            try:
                return locator.ask_overpass('q', file, wait=0), post.call_count, json.loads(file.read_text(encoding='utf-8'))
            except ValueError as why:
                return str(why), post.call_count, json.loads(file.read_text(encoding='utf-8'))

    def test_a_partial_answer_is_asked_again_and_not_kept(self):
        whole = '{"elements":[1,2]}'
        self.assertEqual(self.ask('{"elements":[1],"remark":"runtime error"}', whole), ([1, 2], 2, json.loads(whole)))

    def test_only_partial_answers_stop(self):
        said, asked, _ = self.ask(*['{"elements":[],"remark":"runtime error"}']*4)
        self.assertEqual(asked, 4)
        self.assertIn('only part', said)


if __name__ == '__main__':
    unittest.main(buffer=True)
