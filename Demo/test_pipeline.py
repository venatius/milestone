"""Checks on the checks: feed the pipeline bad data on purpose and confirm that it stops.

    python -X utf8 Demo/test_pipeline.py
Works in a temporary folder. It never touches the real database or the live site.
"""
import csv
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

import locate_projects as locator
import photo_strips as strips
import run_pipeline as pipe

SITE = (pipe.PROJECT/'demo.html').is_file() and pipe.DB.is_file()   # both stay out of the shared repo

HEAD = ['project_number', 'project_id', 'project_name', 'project_status', 'percent_completed', 'project_start_date', 'project_end_date',
        'completion_date', 'master_project_en', 'area_name_en', 'no_of_units', 'no_of_villas', 'load_timestamp']


def rows(n=100, day='2026-01-01', **change):
    base = [dict(zip(HEAD, [i, 900+i, f'P{i}', 'ACTIVE', '40', '2025-01-01', '2027-01-01', '', 'Testville', 'Area', 10, 0, day+' 10:00:00'])) for i in range(1, n+1)]
    base[0].update(change)
    return base


class Intake(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.dir = Path(self.box.name)
        self.db = pipe.database(self.dir/'t.db')

    def tearDown(self):
        self.db.close()
        self.box.cleanup()

    def load(self, data, head=HEAD, name='projects_test.csv'):
        path = self.dir/name
        with open(path, 'w', encoding='utf-8', newline='') as h:
            w = csv.DictWriter(h, head, extrasaction='ignore')
            w.writeheader()
            w.writerows(data)
        return pipe.intake(pipe.Run(), self.db, path)

    def test_good_file_is_saved_and_changes_are_logged(self):
        self.load(rows())
        self.load(rows(day='2026-01-08', project_end_date='2027-06-01'))
        got = [tuple(r) for r in self.db.execute('select number, field, old, new from changes')]
        self.assertEqual(got, [(1, 'due', '2027-01-01', '2027-06-01')])

    def test_older_file_added_later_still_gives_the_right_changes(self):
        self.load(rows(day='2026-01-08', project_status='FINISHED'))
        self.load(rows())
        self.assertEqual([tuple(r) for r in self.db.execute('select taken, field, old, new from changes')], [('2026-01-08', 'status', 'ACTIVE', 'FINISHED')])

    def test_missing_column_stops(self):
        with self.assertRaises(pipe.Stop):
            self.load(rows(), [h for h in HEAD if h != 'project_end_date'])

    def test_half_a_file_stops(self):
        self.load(rows())
        with self.assertRaises(pipe.Stop):
            self.load(rows(50, '2026-01-08'))
        self.assertEqual(self.db.execute('select count(*) from snapshots').fetchone()[0], 1)

    def test_repeated_project_stops(self):
        with self.assertRaises(pipe.Stop):
            self.load(rows(project_number=2))

    def test_impossible_progress_stops(self):
        with self.assertRaises(pipe.Stop):
            self.load(rows(percent_completed='400'))

    def test_dld_page_layout_is_read_too(self):
        head = ['PROJECT_NUMBER', 'PROJECT_EN', 'PROJECT_STATUS', 'PERCENT_COMPLETED', 'START_DATE', 'END_DATE', 'COMPLETION_DATE', 'MASTER_PROJECT_EN', 'AREA_EN', 'CNT_UNIT', 'CNT_VILLA', 'DEVELOPER_EN']
        taken = self.load([dict(zip(head, [7, 'Seven', 'ACTIVE', '12.5', '2026-01-01 00:00:00', '2028-01-01 00:00:00', '', 'Testville', 'Area', 9, 0, 'Dev']))], head, 'projects-2026-02-03.csv')
        r = self.db.execute('select * from projects').fetchone()
        self.assertEqual((taken, r['name_en'], r['percent'], r['due']), ('2026-02-03', 'Seven', 12.5, '2028-01-01'))


    def test_facts_missing_from_the_dld_page_are_kept(self):
        self.load(rows(project_status='NOT_STARTED', percent_completed='0'))
        head = ['PROJECT_NUMBER', 'PROJECT_EN', 'PROJECT_STATUS', 'PERCENT_COMPLETED', 'START_DATE', 'END_DATE', 'COMPLETION_DATE', 'MASTER_PROJECT_EN', 'AREA_EN', 'CNT_UNIT']
        self.load([dict(zip(head, [i, f'P{i}', 'ACTIVE', '' if i == 1 else '40', '2025-01-01 00:00:00', '2027-01-01 00:00:00', '', '', 'Area', 12])) for i in range(1, 101)], head, 'projects-2026-01-08.csv')
        self.assertEqual(self.db.execute("select count(*) from projects where taken='2026-01-08' and master='Testville' and project_id<>''").fetchone()[0], 100)
        self.assertEqual(self.db.execute('select count(*) from changes').fetchone()[0], 0)


    def test_a_fuller_file_from_the_same_day_replaces_the_smaller_one(self):
        head = ['PROJECT_NUMBER', 'PROJECT_EN', 'PROJECT_STATUS', 'PERCENT_COMPLETED', 'START_DATE', 'END_DATE', 'COMPLETION_DATE', 'MASTER_PROJECT_EN', 'AREA_EN']
        web = lambda n: [dict(zip(head, [i, f'P{i}', 'ACTIVE', '50', '2025-01-01', '2027-01-01', '', 'Testville', 'Area'])) for i in range(1, n+1)]
        self.load(rows())
        for n, seen in ((10, 10), (100, 100), (10, 100)):   # a smaller file never replaces a fuller one
            self.load(web(n), head, 'projects-2026-02-01.csv')
            self.assertEqual(self.db.execute("select count(*), sum(seen='2026-02-01') from projects where taken='2026-02-01'").fetchone()[:], (100, seen))

    def test_a_larger_file_from_the_same_day_keeps_projects_only_the_first_one_had(self):
        head = ['PROJECT_NUMBER', 'PROJECT_EN', 'PROJECT_STATUS', 'PERCENT_COMPLETED', 'START_DATE', 'END_DATE', 'COMPLETION_DATE', 'MASTER_PROJECT_EN', 'AREA_EN']
        web = lambda ids: [dict(zip(head, [i, f'P{i}', 'ACTIVE', '50', '2025-01-01', '2027-01-01', '', 'Testville', 'Area'])) for i in ids]
        self.load(rows())
        self.load(web([1, 2, 500]), head, 'projects-2026-02-01.csv')
        self.load(web(range(1, 101)), head, 'projects-2026-02-01.csv')
        self.assertEqual(self.db.execute("select count(*), sum(number=500) from projects where taken='2026-02-01'").fetchone()[:], (101, 1))

    def test_page_file_refreshes_some_and_keeps_the_rest(self):
        full = rows(200)
        for r in full[100:]:
            r['project_start_date'] = '2026-01-01'
        self.load(full)
        head = ['PROJECT_NUMBER', 'PROJECT_EN', 'PROJECT_STATUS', 'PERCENT_COMPLETED', 'START_DATE', 'END_DATE', 'COMPLETION_DATE', 'MASTER_PROJECT_EN', 'AREA_EN', 'CNT_UNIT']
        page = [dict(zip(head, [i, f'P{i}', 'ACTIVE', '55' if i == 150 else '40', '2026-01-01', '2027-01-01', '', '', 'Area', 12])) for i in range(101, 201)]
        self.load(page, head, 'projects-2026-02-01.csv')
        self.assertEqual(self.db.execute("select seen, count(*) from projects where taken='2026-02-01' group by seen order by seen").fetchall()[0][1], 100)
        self.assertEqual([tuple(r) for r in self.db.execute('select number, field, new from changes')], [(150, 'percent', '55.0')])
        with self.assertRaises(pipe.Stop):
            self.load(page[:50], head, 'projects-2026-03-01.csv')


class Gate(unittest.TestCase):
    """A person's look may cover only what that person could see."""
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.db = pipe.database(Path(self.box.name)/'t.db')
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
        got = self.db.execute(f"select number from projects p where {pipe.COMMUNITY}='Business Bay' order by number").fetchall()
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
        pipe.approve(self.db, pipe.shown_places(self.box.name, slug))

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
        code = pipe.sheet_code({1: (55.2, 25.1), 2: (55.3, 25.1)})
        self.assertEqual(code, pipe.sheet_code({2: (55.3, 25.1), 1: (55.2, 25.1)}))
        self.assertNotEqual(code, pipe.sheet_code({1: (55.2, 25.10001), 2: (55.3, 25.1)}))
        self.assertNotEqual(code, pipe.sheet_code({1: (55.2, 25.1)}))

    def test_a_location_missing_from_the_sheet_still_waits(self):
        self.sheet('one', 1)
        self.look()
        self.assertEqual(self.looked(), [1])

    def test_small_moves_do_not_add_up(self):
        self.db.execute("update positions set looked='2026-01-01', decided_by='auto' where number=1")
        was, seen = pipe.locator.locate, []
        try:
            for step, level in ((1, 'plots'), (1.2, 'review'), (2, 'plots')):   # 11, 13, then 22 m from the point a person saw
                spot = lambda n: [55.2, 25.1+.0001*step] if n == 1 else [55.2+n/1000, 25.1]
                pipe.locator.locate = lambda *a: ({n: dict(point=spot(n), level=level if n == 1 else 'plots', reason='', fam='', osm='', developer='') for n in range(1, 8)}, None)
                pos, _ = pipe.place(pipe.Run(), self.db, dict(name='One', slug='one'), [{}]*7, Path(self.box.name))
                seen.append((pos[1]['lat'], bool(pos[1]['looked'])))
        finally:
            pipe.locator.locate = was
        self.assertEqual(seen, [(25.1, True), (25.1, True), (25.1002, False)])

    def test_a_researched_point_fills_a_gap_but_still_needs_a_look(self):
        was = pipe.locator.locate, pipe.DATA
        pipe.DATA = Path(self.box.name)
        spots = [dict(number=n, lon=55.21, lat=25.11, sources=['https://www.a.example/x', 'https://b.example/y']) for n in (1, 2, 3)]+[dict(number=4, lon=55.21, lat=25.11, sources=['https://www.a.example/x', 'https://b.example/y'], instead=True)]
        (pipe.DATA/'researched-positions.json').write_text(json.dumps(spots), encoding='utf-8')
        self.db.execute("update positions set level='review', decided_by='person' where number=3")
        pipe.locator.locate = lambda *a: ({n: dict(point=None if n in (1, 3) else [55.2+n/1000, 25.1], level='review' if n in (1, 3) else 'plots', reason='No source', fam='', osm='', developer='') for n in range(1, 8)}, None)
        try:
            pos, _ = pipe.place(pipe.Run(), self.db, dict(name='One', slug='one'), [{}]*7, Path(self.box.name))
        finally:
            pipe.locator.locate, pipe.DATA = was
        self.assertEqual((pos[1]['level'], pos[1]['lon'], pos[1]['looked']), ('sources', 55.21, None))
        self.assertEqual(pos[2]['level'], 'plots')    # an automatic match is not replaced
        self.assertEqual((pos[4]['level'], pos[4]['looked']), ('sources', None))   # unless the researched point is marked as the better one
        self.assertEqual(pos[3]['level'], 'review')   # and neither is a person's decision

    @unittest.skipUnless(SITE, 'needs the local site and database')
    def test_only_the_chosen_areas_images_are_copied(self):
        data = pipe.page_data((pipe.PROJECT/'demo.html').read_text(encoding='utf-8'))
        one, two, everything = pipe.page_files(data, {'arjan'}), pipe.page_files(data, {'furjan'}), pipe.page_files(data)
        self.assertTrue(one and two and one | two < everything)
        self.assertFalse(one & two)


@unittest.skipUnless(SITE, 'needs the local site and database')
class Page(unittest.TestCase):
    """Damage a copy of the built page and confirm the last check catches it."""
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.live = pipe.PROJECT/'demo.html'
        self.data = pipe.page_data(self.live.read_text(encoding='utf-8'))
        text = (pipe.PROJECT/'demo-dubai.js').read_text(encoding='utf-8')
        self.dubai = json.loads(text[text.index('{'):].rstrip().rstrip(';'))
        self.slugs = {'arjan'}   # as if only Arjan had been updated on this run
        self.db = pipe.database()
        self.taken = self.dubai['snapshot']
        self.mine = [p for p in self.data['projects'] if p.get('community') == 'arjan']

    def tearDown(self):
        if hasattr(self, 'db'):
            self.db.close()
        self.box.cleanup()

    def verify(self):
        new = Path(self.box.name)/'new.html'
        new.with_name('demo-dubai.js').write_text('window.DUBAI='+json.dumps(self.dubai)+';\n', encoding='utf-8')
        new.write_text('<script id="evidence" type="application/json">'+json.dumps(self.data)+'</script>', encoding='utf-8')
        pipe.check_page(pipe.Run(), new, self.live, self.db, self.taken, self.slugs)

    def stops(self):
        with self.assertRaises(pipe.Stop):
            self.verify()

    def test_the_real_page_passes(self):
        self.verify()

    def test_wrong_progress_stops(self):
        self.mine[0]['percent'] = 12.34
        self.stops()

    def test_charts_on_a_held_project_stop(self):
        held = next(p for p in self.mine if not p['point'])
        self.data['signals'][held['id']] = dict(radar=[], optical=[])
        self.stops()

    def test_missing_image_stops(self):
        next(p for p in self.mine if p['point'])['frames']['file'] = 'ms-hr-not-there.jpg'
        self.stops()

    def test_missing_close_photo_stops(self):
        next(p for p in self.mine if p['point'])['frames']['close']['file'] = 'ms-cl-not-there.jpg'
        self.stops()

    def test_every_close_photo_matches_its_dates(self):
        for p in self.data['projects']:
            if p.get('frames'):
                self.assertEqual(len(p['frames']['close']['sharp']), len(p['frames']['dates']), p['id'])
                self.assertLess(p['frames']['close']['span'], p['frames']['span'], p['id'])

    def test_lost_project_stops(self):
        self.data['projects'] = [p for p in self.data['projects'] if p['id'] != 'af-2395']
        self.stops()

    def test_project_missing_from_the_dubai_list_stops(self):
        self.dubai['rows'].pop()
        self.stops()

    def test_wrong_date_in_the_dubai_list_stops(self):
        self.dubai['rows'][5][7] = '2099-01-01'
        self.stops()

    def test_broken_script_stops(self):
        page = Path(self.box.name)/'broken.html'
        page.write_text("<script>const a='it's broken'</script>", encoding='utf-8')
        with self.assertRaises(pipe.Stop):
            pipe.check_script(pipe.Run(), page)

    def test_change_in_another_community_stops(self):
        next(p for p in self.data['projects'] if p['id'] == 'af-2395')['point'] = [55.2, 25.1]
        self.stops()


def fake_satellite(run, com, box, months, cache, share):
    run.check('satellite', 'Made up', com['slug'] != 'bad', com['slug'])
    if com['slug'] == 'crash':
        raise OSError('disk full')
    return None, box


class Shadow(unittest.TestCase):
    def test_only_the_impossible_month_is_left_empty(self):
        sites = {'a': {'optical': [[.2, .1, .3], [2.1, .4, .1], None, [-1, 1, .2]]}, 'b': {'optical': [[.5, 0, .2]]}}
        self.assertEqual(pipe.drop_shadow(sites), {'a': 1})
        self.assertEqual(sites['a']['optical'], [[.2, .1, .3], None, None, [-1, 1, .2]])


class Together(unittest.TestCase):
    """Several areas at once: a failure in one must stop the run, and no area may lose its answer."""
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.was = pipe.fetch_satellite, pipe.measure, pipe.fetch_photos
        pipe.fetch_satellite = fake_satellite
        pipe.measure = lambda run, com, *a: {'sites': com['slug']}
        pipe.fetch_photos = lambda run, com, *a: {'photo': com['slug']}

    def tearDown(self):
        pipe.fetch_satellite, pipe.measure, pipe.fetch_photos = self.was
        self.box.cleanup()

    def jobs(self, run, *slugs):
        return [(dict(slug=s, name=s.title()), {}, {}, [], [], [], Path(self.box.name), {}, 5, run.started, False) for s in slugs]

    def test_every_area_gets_its_own_answer(self):
        run = pipe.Run()
        done = pipe.all_areas(run, self.jobs(run, 'one', 'two'), 1, Path(self.box.name))
        self.assertEqual({k: v['pics']['photo'] for k, v in done.items()}, {'one': 'one', 'two': 'two'})
        self.assertEqual([c[0] for c in run.checks], ['satellite, One', 'satellite, Two'])

    def test_one_failed_or_broken_area_stops_the_run(self):
        for slugs in (('one', 'bad'), ('crash', 'one')):
            with self.assertRaises(pipe.Stop):
                pipe.all_areas(pipe.Run(), self.jobs(pipe.Run(), *slugs), 1, Path(self.box.name))

    def test_separate_processes_share_one_limit_and_report_a_failure(self):
        """Real processes. The areas have no usable data, so both must come back as failed, not hang or vanish."""
        pipe.fetch_satellite, pipe.measure, pipe.fetch_photos = self.was
        run = pipe.Run()
        jobs = [(j[0], *j[1:3], None, *j[4:]) for j in self.jobs(run, 'one', 'two')]
        with self.assertRaises(pipe.Stop) as why:
            pipe.all_areas(run, jobs, 2, Path(self.box.name))
        self.assertIn('One', str(why.exception))
        self.assertIn('Two', str(why.exception))

    def test_tiles_are_saved_whole_even_when_two_areas_want_the_same_one(self):
        import concurrent.futures as cf
        import fetch_site_frames as photos
        class Answer:
            content = b'x'*200_000
            def raise_for_status(self): pass
        photos.setup(Path(self.box.name)/'tiles', 60, {'k': {'itemURL': 'u'}}, {})
        photos.L = type('L', (), {'s': type('S', (), {'get': staticmethod(lambda *a, **k: Answer())})()})()
        try:
            with cf.ThreadPoolExecutor(12) as pool:
                self.assertTrue(all(pool.map(photos.tile, [('k', 1, 2, 3)]*60)))
        finally:
            photos.L = __import__('threading').local()
        self.assertEqual([f.stat().st_size for f in (Path(self.box.name)/'tiles').iterdir()], [200_000])


@unittest.skipUnless(SITE and (Path.home()/'.milestone-cache').is_dir(), 'needs the local database and saved downloads')
class Positions(unittest.TestCase):
    def test_automatic_positions_against_the_reviewed_community(self):
        """Al Furjan was placed by hand first. Every position the matcher approves there must be close to it."""
        cache = Path.home()/'.milestone-cache'
        truth = {p['number']: p for p in json.loads((pipe.DATA/'al-furjan-projects-2026-12-22.json').read_text(encoding='utf-8'))}
        extra = pipe.buildings_index(cache)
        db = pipe.database()
        todo = [dict(number=r['number'], area=r['area'], completed=r['completed'], large=r['villas'] >= 20, names=extra.get(r['project_id'], {}).get('names', []), plots=extra.get(r['project_id'], {}).get('plots', []))
                for r in db.execute("select * from projects where master='Al Furjan' and taken='2026-11-01'")]
        db.close()
        found, _ = locator.locate(todo, cache, 'osm-furjan')
        gaps = {n: locator.metres(d['point'], truth[n]['point']) for n, d in found.items() if d['level'] != 'review' and truth[n]['point']}
        print(f'\nAl Furjan: {len(gaps)} of {len(found)} approved, middle error {sorted(gaps.values())[len(gaps)//2]:.0f} m, largest {max(gaps.values()):.0f} m')
        self.assertGreater(len(gaps), 30)
        self.assertLess(max(gaps.values()), 100)


class PhotoDates(unittest.TestCase):
    """Two strips side by side in one release: the west was taken on 8 April, the east on 20 February."""
    WEST, EAST = [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]], [[1, 0], [2, 0], [2, 1], [1, 1], [1, 0]]

    def strip(self, date, ring, lo='16', hi='19'):
        return dict(date=date, lo=lo, hi=hi, sat='LG01', who='Vantor', res='0.34', rings=[ring])

    def photo(self, date='2025-04-08'):
        return dict(dates=[dict(date=date, release='2026-01-29', provider='x', resolution='1', satellite='LG02', url='https://livingatlas.arcgis.com/wayback/#active=7&mapCenter=55.1%2C25.1%2C18')])

    def fix(self, point, shapes, date='2025-04-08'):
        sites = {'a': self.photo(date)}
        changes, unclear = strips.correct(sites, {'a': point}, {'7': shapes})
        return sites['a']['dates'][0], changes, unclear

    def test_each_project_gets_the_date_of_its_own_strip(self):
        both = [self.strip('20250408', self.WEST), self.strip('20250220', self.EAST)]
        self.assertEqual(self.fix((.5, .5), both)[0]['date'], '2025-04-08')
        got, changes, unclear = self.fix((1.5, .5), both)
        self.assertEqual((got['date'], got['satellite'], got['provider'], unclear), ('2025-02-20', 'LG01', 'Vantor', []))
        self.assertEqual(changes, [('a', '2026-01-29', '2025-04-08', '2025-02-20')])

    def test_an_unclear_date_is_kept_and_reported(self):
        two = [self.strip('20250408', self.WEST), self.strip('20250220', self.WEST)]
        for shapes in (two, [self.strip('20250220', self.EAST)]):
            got, changes, unclear = self.fix((.5, .5), shapes)
            self.assertEqual((got['date'], changes, len(unclear)), ('2025-04-08', [], 1))

    def test_a_strip_for_another_zoom_level_does_not_count(self):
        self.assertEqual(strips.at([self.strip('20250220', self.WEST, hi='17')], (.5, .5), 18), {})

    def test_a_hole_in_a_strip_is_outside_it(self):
        self.assertFalse(strips.inside(.5, .5, [self.WEST, [[.4, .4], [.6, .4], [.6, .6], [.4, .6], [.4, .4]]]))

    def test_other_dates_in_an_area_photo_are_listed(self):
        both = [self.strip('20250408', self.WEST), self.strip('20250220', self.EAST)]
        self.assertEqual(strips.others(both, [(.5, .5), (1.5, .5)], '2025-04-08'), ['2025-02-20'])


if __name__ == '__main__':
    unittest.main(verbosity=1)
