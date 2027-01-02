"""Checks on the last steps: the records, the look by a person, the check of the built page, and publishing all or nothing.

    python -X utf8 Demo/test_publish.py
Uses a made-up area in a temporary folder. Only the class Page needs the local site and database, and is skipped without them.
"""
import contextlib
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

import fetch_site_frames as photos
import locate_projects as locator
import run_pipeline
import safe_files
from pipeline import checks, common, intake, locate, photo_sheets, publish, records, satellite

SITE = (common.PROJECT/'demo.html').is_file() and common.DB.is_file()   # both stay out of the shared repo


class Files(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.dir = Path(box.name)
        for name in ('a', 'b', 'c'):
            (self.dir/f'{name}.new').write_text('new')
        for name in ('a', 'b'):
            (self.dir/name).write_text('old')
        self.pairs = [(self.dir/f'{n}.new', self.dir/n) for n in ('a', 'c', 'b')]   # c does not exist yet

    def now(self):
        return {p.name: p.read_text() for p in self.dir.iterdir() if p.is_file() and p.suffix != '.new'}

    def test_all_files_are_replaced(self):
        safe_files.replace_all(self.pairs, self.dir/'backup')
        self.assertEqual(self.now(), dict(a='new', b='new', c='new'))
        self.assertFalse((self.dir/'backup').exists())

    def test_any_failure_puts_every_file_back(self):
        for why in (OSError('disk full'), KeyboardInterrupt()):
            for turn in (1, 2, 3):
                real, calls = safe_files.swap, []
                def swap(part, goal):
                    calls.append(goal)
                    if len(calls) == turn:
                        raise why
                    real(part, goal)
                with self.subTest(turn=turn, why=why), mock.patch.object(safe_files, 'swap', swap), self.assertRaises(type(why)):
                    safe_files.replace_all(self.pairs, self.dir/'backup')
                self.assertEqual(self.now(), dict(a='old', b='old'))

    def test_a_locked_file_does_not_stop_the_others_going_back(self):
        real = safe_files.swap
        def locked(part, goal):
            if goal.name == 'b':
                raise PermissionError('in use')
            real(part, goal)
        with mock.patch.object(safe_files, 'swap', locked), self.assertRaises(PermissionError):
            safe_files.replace_all(self.pairs, self.dir/'backup')
        self.assertEqual(self.now(), dict(a='old', b='old'))

    def half(self, then=None):
        """The third file fails, and after that the first one is in use too."""
        real, failed = safe_files.swap, []
        def swap(part, goal):
            if goal.name == 'b':
                failed.append(goal)
            if failed and goal.name in 'ab':
                raise PermissionError('in use')
            real(part, goal)
        with mock.patch.object(safe_files, 'swap', swap), self.assertRaisesRegex(safe_files.HalfDone, 'use a, then run'):
            safe_files.replace_all(self.pairs, self.dir/'publish-1')
        self.assertEqual(self.now(), dict(a='new', b='old'))

    def test_an_unfinished_change_is_undone_by_the_next_update(self):
        self.half()
        safe_files.only_one(self.dir).close()
        (self.dir/'run-lock.db').unlink()
        self.assertEqual(self.now(), dict(a='old', b='old'))

    def test_an_unfinished_change_never_overwrites_later_work(self):
        self.half()
        (self.dir/'a').write_text('edited since')
        safe_files.only_one(self.dir).close()
        (self.dir/'run-lock.db').unlink()
        self.assertEqual(self.now(), dict(a='edited since', b='old'))

    def test_a_crash_in_the_middle_is_undone_by_the_next_update(self):
        code = ("import os, sys; sys.path.insert(0, sys.argv[1]); import safe_files as s; from pathlib import Path; d = Path(sys.argv[2]); real, n = s.swap, []\n"
                "def swap(part, goal):\n    if goal.parent == d and goal.name in 'abc': n.append(1)\n    if len(n) == 3: os._exit(9)\n    real(part, goal)\n"
                "s.swap = swap; s.replace_all([(d/f'{x}.new', d/x) for x in 'acb'], d/'publish-1')")
        self.assertEqual(subprocess.run([sys.executable, '-c', code, str(Path(safe_files.__file__).parent), str(self.dir)]).returncode, 9)
        self.assertEqual((self.dir/'a').read_text(), 'new')
        safe_files.only_one(self.dir).close()
        self.assertEqual([(self.dir/x).read_text() if (self.dir/x).exists() else None for x in 'abc'], ['old', 'old', None])

    def test_a_missing_new_file_changes_nothing(self):
        (self.dir/'b.new').unlink()
        with self.assertRaises(FileNotFoundError):
            safe_files.replace_all(self.pairs, self.dir/'backup')
        self.assertEqual(self.now(), dict(a='old', b='old'))

    def test_a_file_that_cannot_be_written_leaves_the_old_one(self):
        with self.assertRaises(TypeError):
            safe_files.save(self.dir/'a', {1, 2})
        self.assertEqual(self.now(), dict(a='old', b='old'))


def row(number, **change):
    base = dict(number=number, project_id=str(900+number), name_ar='', name_en=f'Home {number}', status='ACTIVE', percent=40.0, start='2025-01-01', due='2027-01-01', completed='', units=60, villas=5,
                developer='Dev', master='Testville', area='Area', escrow='Bank', description='Homes', seen='2026-01-01')
    return base | change


def spot(number, **change):
    return dict(number=number, lon=55.2+number/1000, lat=25.1, level='verified', reason='', fam='home', osm='way/1', developer='Dev', decided_by='auto', updated='', looked='2026-01-01') | change


class Records(unittest.TestCase):
    COM = dict(name='Testville', slug='t', prefix='t', master='Testville')

    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.dir = Path(box.name)
        change = mock.patch.object(common, 'DATA', self.dir)
        change.start()
        self.addCleanup(change.stop)

    def make(self, *rows, com=COM, **places):
        pos = {r['number']: spot(r['number']) for r in rows} | {int(k[1:]): v for k, v in places.items()}
        return {p['number']: p for p in records.records(com, rows, {}, pos, '2026-02-01')}

    def test_every_dld_value_lands_in_its_own_field(self):
        p = self.make(row(1, completed='2026-01-05'))[1]
        self.assertEqual([p[k] for k in ('id', 'status', 'percent', 'start', 'due', 'completed', 'units', 'villas', 'developerRecord', 'snap', 'point', 'match')],
                         ['t-1', 'ACTIVE', 40.0, '2025-01-01', '2027-01-01', '2026-01-05', 60, 5, 'Dev', '2026-01-01', [55.201, 25.1], 'good'])

    def test_a_passed_end_date_is_judged_on_the_records_own_date(self):
        got = self.make(row(1, due='2025-12-31'), row(2, due='2026-01-15'), row(3, due='2025-12-31', status='FINISHED', percent=100))   # the file is from February, the records from 1 January
        self.assertEqual([len(got[n]['flags']) for n in (1, 2, 3)], [1, 0, 0])

    def test_a_held_project_has_no_point(self):
        p = self.make(row(1), _1=spot(1, level='review', reason='On a road.'))[1]
        self.assertEqual((p['point'], p['match'], p['developer'], p['positionText']), (None, 'unconfirmed', None, 'Waiting for a position check. On a road.'))

    def test_a_point_inside_another_projects_outline_is_marked(self):
        ring = [[55.2005, 25.0995], [55.2015, 25.0995], [55.2015, 25.1005], [55.2005, 25.1005], [55.2005, 25.0995]]   # around project 1
        for owner, match in ((1, 'good'), (2, 'approximate')):
            (self.dir/'feature-outlines.json').write_text(json.dumps(dict(projects=[dict(number=owner, shape=ring)])), encoding='utf-8')
            got = self.make(row(1), row(2))
            self.assertEqual((got[1]['match'], got[2]['match']), (match, 'good'))
        self.assertIn("inside another project's outline", got[1]['positionText'])
        self.assertEqual(got[1]['point'], [55.201, 25.1])   # the point a person approved stays

    def test_villas_come_from_dld_even_for_a_reviewed_community(self):
        old = dict(number=1, name='Villas West', kind='Community', developer='D', villas=521, floors=None, plotArea=None, plotCode=None, parcel=None, match='good', evidence='F', note=None, osm=None, listing=None, point=[55.201, 25.1])
        (self.dir/'reviewed.json').write_text(json.dumps([old]), encoding='utf-8')
        p = self.make(row(1, villas=0), com=dict(self.COM, reviewed='reviewed.json'))[1]
        self.assertEqual((p['name'], p['villas']), ('Villas West', 0))


BUILD = """
import json, sys
from pathlib import Path
a = dict(zip(sys.argv[1::2], sys.argv[2::2]))
wait, out = Path(a['--waiting']), Path(a['--out'])
page = dict(projects=[], signals={}, frames={}, maps={}, thumbs={}, wide={})
for slug in a['--areas'].split(','):
    area = json.loads((wait/f'community-{slug}.json').read_text(encoding='utf-8'))
    page['signals'].update(area['signals'])
    page['projects'] += [dict(p, community=slug, frames=area['photos']['sites'].get(p['id'])) for p in area['projects']]
change = Path(__file__).with_name('change.json')
if change.exists(): page['projects'][0].update(json.loads(change.read_text()))
out.write_text('<script id="evidence" type="application/json">'+json.dumps(page)+'</script>', encoding='utf-8')
out.with_name('demo-dubai.js').write_text('window.DUBAI='+(wait/'dubai-registry.json').read_text(encoding='utf-8')+';', encoding='utf-8')
"""


class WholeRun(unittest.TestCase):
    """The real command on a made-up area of eight projects. Only the downloads and the page builder are replaced."""
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.dir = Path(box.name)
        data, self.sat = self.dir/'Data', self.dir/'Images'/'Satellite'
        data.mkdir()
        self.data, self.cache = data, self.dir/'cache'
        (data/'pipeline-communities.json').write_text(json.dumps([Records.COM]), encoding='utf-8')
        (data/'buildings_2026-01-01.csv').write_text('project_id,project_name_en,parcel_id,floors,property_sub_type_en\n', encoding='utf-8')
        (self.dir/'build.py').write_text(BUILD, encoding='utf-8')
        self.points = {n: [55.2+n/1000, 25.1] for n in range(1, 9)}
        self.export()
        found = lambda *a: ({n: dict(point=p, level='verified', reason='', fam=None, osm=None, developer='Dev') for n, p in self.points.items()}, None)
        files = dict(PROJECT=self.dir, DATA=data, SAT=self.sat, DB=data/'milestone.db', REVIEW=data/'position-review.csv',
                     CONFIG=data/'pipeline-communities.json')
        for where, change in ((common, files), (publish, dict(BUILDER=self.dir/'build.py')), (checks, dict(check_script=lambda *a: None)),
                              (locate, dict(refresh_places=lambda *a: None)), (locator, dict(locate=found)),
                              (satellite, dict(fetch_satellite=lambda run, com, box, *a: (None, box), measure=self.measure)),
                              (photo_sheets, dict(esri_releases=lambda *a: {}, fetch_photos=self.photos))):
            for name, value in change.items():
                patch = mock.patch.object(where, name, value)
                patch.start()
                self.addCleanup(patch.stop)

    def export(self, day='2026-01-01', percent=40):
        head = 'project_number,project_id,project_name,project_status,percent_completed,project_start_date,project_end_date,completion_date,master_project_en,area_name_en,no_of_units,no_of_villas,load_timestamp'
        lines = [f'{n},{900+n},Home {n},ACTIVE,{percent},2025-01-01,2027-01-01,,Testville,Area,60,5,{day}' for n in self.points]
        (self.data/f'projects_{day}.csv').write_text('\n'.join([head, *lines])+'\n', encoding='utf-8')

    @staticmethod
    def measure(run, com, sites, *a):
        return dict(sites={k: dict(radar=[], optical=[]) for k in sites}, scenes={}, frames={})

    @staticmethod
    def photos(run, com, sites, *a):
        out = {}
        for k in sites:
            for kind in ('hr', 'cl'):
                Image.new('RGB', (512, 512), 'gray').save(photos.SAT/f'ms-{kind}-{k}.jpg')
            out[k] = dict(file=f'ms-hr-{k}.jpg', columns=1, span=300, dates=[dict(date='2026-01-01')], close=dict(file=f'ms-cl-{k}.jpg', span=170))
        return dict(sites=out)

    def go(self, *args):
        with mock.patch('sys.argv', ['x', '--cache', str(self.cache), '--together', '1', *args]):
            code = run_pipeline.main()
        with contextlib.closing(sqlite3.connect(self.data/'milestone.db')) as db:
            self.result = db.execute('select result from runs order by rowid desc limit 1').fetchone()[0]
        return code

    def published(self):
        """Every file the site is made of."""
        files = [self.dir/'demo.html', self.dir/'demo-dubai.js', *self.data.glob('*.json'), *self.sat.glob('ms-*.jpg')]
        return {f.name: f.read_bytes() for f in files if f.is_file()}

    def code(self):
        return checks.sheet_code(checks.shown_places(self.cache/'waiting', 't'))

    def test_nothing_new_is_published_before_a_person_looked(self):
        before = self.published()
        self.assertEqual(self.go(), 1)
        self.assertIn('Every new position has been looked at once. 8 new', self.result)
        self.assertEqual(self.published(), before)
        self.assertEqual(self.go('--looked', '000000'), 1)   # a code from another photo sheet
        self.assertEqual(self.published(), before)
        self.assertEqual(self.go('--looked', self.code()), 0)   # the first publication: there is no older site to keep
        now = self.published()
        self.assertLess({'demo.html', 'demo-dubai.js', 'community-t.json', 'dubai-registry.json', 'ms-hr-t-1.jpg'}, set(now))
        self.assertEqual(len(list((self.dir/'Notes'/'Run Logs').glob('*.md'))) > 0, True)
        self.points[3] = [55.203, 25.101]   # one location moves 111 metres
        self.assertEqual(self.go(), 1)
        self.assertIn('1 new', self.result)
        self.assertEqual(self.published(), now)

    def test_a_practice_run_publishes_nothing(self):
        before = self.published()
        self.assertEqual(self.go('--no-publish'), 0)
        self.assertIn('8 new positions need a look', self.result)
        self.assertEqual(self.published(), before)

    def ready(self):
        self.go()
        self.assertEqual(self.go('--looked', self.code()), 0)
        self.export('2026-01-08', 55)
        return self.published()

    def test_a_failure_while_publishing_leaves_the_old_site(self):
        before = self.ready()
        real = safe_files.swap
        def full(part, goal):
            if Path(goal).name == 'demo.html' and b'55.0' in Path(part).read_bytes():   # the last file. Putting the old one back works
                raise OSError('disk full')
            real(part, goal)
        with mock.patch.object(safe_files, 'swap', full):
            self.assertEqual(self.go(), 1)
        self.assertTrue(self.result.startswith('Stopped. The live site was not changed.'), self.result)
        self.assertIn('disk full', self.result)
        self.assertEqual(self.published(), before)
        self.assertEqual(self.go(), 0)
        self.assertIn(b'55.0', self.published()['demo.html'])

    def test_a_page_that_differs_from_dld_is_not_published(self):
        before = self.ready()
        for wrong in (dict(villas=521), dict(units=5), dict(completed='2026-01-01'), dict(status='FINISHED')):
            (self.dir/'change.json').write_text(json.dumps(wrong))
            self.assertEqual(self.go(), 1, wrong)
            self.assertIn('Page values equal the DLD file', self.result)
            self.assertEqual(self.published(), before)

    def test_repair_reads_the_saved_page_file_again(self):
        self.ready()
        (self.data/'projects_2026-01-08.csv').unlink()
        head = 'PROJECT_NUMBER,PROJECT_EN,PROJECT_STATUS,PERCENT_COMPLETED,START_DATE,END_DATE,COMPLETION_DATE,DESCRIPTION_EN,AREA_EN,CNT_LAND,CNT_BUILDING,CNT_VILLA,CNT_UNIT,MASTER_PROJECT_EN'
        lines = [f'{n},Home {n},ACTIVE,41,2025-01-01,2027-01-01,,Homes,Area,0,1,5,60,' for n in self.points]
        (self.data/'projects-2026-01-08.csv').write_text('\n'.join([head, *lines])+'\n', encoding='utf-8')
        self.assertEqual(self.go(), 0)
        good = self.published()
        with contextlib.closing(sqlite3.connect(self.data/'milestone.db')) as db, db:   # what the older version saved
            db.execute("update projects set status='NOT_STARTED', units=0 where taken='2026-01-08'")
            places = db.execute('select * from positions').fetchall()
        self.assertEqual(self.go('--repair'), 0, self.result if hasattr(self, 'result') else '')
        self.assertEqual(self.published(), good)
        with contextlib.closing(sqlite3.connect(self.data/'milestone.db')) as db:
            self.assertEqual(db.execute('select * from positions').fetchall(), places)
            self.assertEqual(db.execute("select distinct field from changes").fetchall(), [('percent',)])
        self.assertTrue(list(self.cache.glob('milestone-before-repair-*.db')))


@unittest.skipUnless(SITE, 'needs the local site and database')
class Page(unittest.TestCase):
    """Damage a copy of the built page and confirm the last check catches it."""
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.live = common.PROJECT/'demo.html'
        self.data = checks.page_data(self.live.read_text(encoding='utf-8'))
        text = (common.PROJECT/'demo-dubai.js').read_text(encoding='utf-8')
        self.dubai = json.loads(text[text.index('{'):].rstrip().rstrip(';'))
        self.slugs = {'arjan'}   # as if only Arjan had been updated on this run
        self.db = intake.database()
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
        checks.check_page(common.Run(), new, self.live, self.db, self.taken, self.slugs)

    def stops(self):
        with self.assertRaises(common.Stop):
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
        with self.assertRaises(common.Stop):
            checks.check_script(common.Run(), page)

    def test_change_in_another_community_stops(self):
        next(p for p in self.data['projects'] if p['id'] == 'af-2395')['point'] = [55.2, 25.1]
        self.stops()

    @unittest.skipUnless(SITE, 'needs the local site and database')
    def test_only_the_chosen_areas_images_are_copied(self):
        data = checks.page_data((common.PROJECT/'demo.html').read_text(encoding='utf-8'))
        one, two, everything = checks.page_files(data, {'arjan'}), checks.page_files(data, {'furjan'}), checks.page_files(data)
        self.assertTrue(one and two and one | two < everything)
        self.assertFalse(one & two)


if __name__ == '__main__':
    unittest.main(buffer=True)
