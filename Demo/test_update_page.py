"""Checks on the Update data page: bad files, other websites, new locations and a crash.

    python -X utf8 Demo/test_update_page.py
Uses a temporary project and a stand-in pipeline. It never touches the real data or the live site.
"""
import http.client
import json
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import run_pipeline
import serve
import update_server as up
from pipeline import intake

HEAD = 'PROJECT_NUMBER,PROJECT_EN,PROJECT_STATUS,PERCENT_COMPLETED,START_DATE,END_DATE,COMPLETION_DATE,MASTER_PROJECT_EN,AREA_EN'
GOOD = HEAD+'\n1,One,ACTIVE,10,2026-01-01,2027-01-01,,Testville,Area\n'
FAKE = '''
import json, pathlib, sqlite3, sys, time
a = sys.argv
here = pathlib.Path(r"%s")
(here/'args.json').write_text(json.dumps(a[1:]))
mode = (here/'mode').read_text()
print('\\n1. Intake: x   [0 s]')
if mode == 'crash': raise RuntimeError('broken')
if mode == 'slow': time.sleep(1.5)
if mode == 'bad':
    print("   STOP  Dates can be read: [1]\\n\\nStopped. The live site was not changed. intake: Dates can be read. [1]"); sys.exit(1)
if '--dld' in a:
    db = sqlite3.connect(here/'Data'/'milestone.db'); db.execute("insert into snapshots values('2026-12-01','f',1,'')"); db.execute("insert into projects(number,name_en,master,taken) values(1,'One','Testville','2026-12-01')"); db.commit(); db.close()
print('   PASS  All needed columns are present')
print('2. Locate: Testville   [1 s]\\n2. Locate: Otherville   [2 s]\\nFinished: locations   [3 s]')
for line in ('Testville | 3. Satellite: Testville   [3 s]', 'Otherville | 3. Satellite: Otherville   [3 s]', 'Testville |    PASS  Only here: 1', 'Testville | 4. Measure: Testville   [4 s]', 'Testville | 5. Photos: Testville   [5 s]',
             'Otherville | 4. Measure: Otherville   [6 s]', 'Testville | Finished: Testville   [7 s]', 'Otherville | 5. Photos: Otherville   [7 s]'): print(line)
if mode == 'one bad': print('Otherville |    STOP  Tiles: 3 missing\\nOtherville | Finished: Otherville   [9 s]\\nStopped. The live site was not changed. Otherville, photos: Tiles.'); sys.exit(1)
print('Otherville | Finished: Otherville   [9 s]')
print('\\n6. Build and check the site   [6 s]\\n\\n7. Publish to the local site   [7 s]')
print('\\nPublished to the local site.\\nReport: Notes\\\\Run Logs\\\\r.md')
'''


class Page(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.dir = Path(self.box.name)
        (self.dir/'Data').mkdir()
        (self.dir/'Data'/'pipeline-communities.json').write_text('[{"slug":"t","name":"Testville","master":"Testville","prefix":"t"},{"slug":"o","name":"Otherville","master":"Otherville","prefix":"o"}]')
        intake.database(self.dir/'Data'/'milestone.db').close()
        (self.dir/'fake.py').write_text(FAKE % self.dir, encoding='utf-8')
        self.old, up.UPDATER = up.UPDATER, up.Updater(self.dir, self.dir/'cache', self.dir/'fake.py')
        (self.dir/'cache').mkdir()
        self.mode('ok')
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), type('Quiet', (serve.Handler,), {'log_message': lambda *a: None}))
        self.port = self.server.server_port
        threading.Thread(target=self.server.serve_forever, args=(.02,), daemon=True).start()

    def tearDown(self):
        self.wait()
        self.server.shutdown()
        self.server.server_close()
        up.UPDATER = self.old
        self.box.cleanup()

    def mode(self, name):
        (self.dir/'mode').write_text(name)

    def ask(self, path, body=None, **change):
        host = f'127.0.0.1:{self.port}'
        head = {'Host': host}
        if body is not None:
            head |= {'Origin': f'http://{host}', 'X-Milestone': 'update'}
        head = {k: v for k, v in (head | {k.replace('_', '-'): v for k, v in change.items()}).items() if v}
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=20)
        c.request('GET' if body is None else 'POST', path, body, head)
        r = c.getresponse()
        text = r.read().decode('utf-8')
        c.close()
        return r.status, json.loads(text) if 'json' in r.headers.get('Content-Type', '') else text

    def wait(self):
        for _ in range(200):
            if not up.UPDATER.busy():
                return
            time.sleep(.05)
        self.fail('The run did not end.')

    def go(self, publish=True):
        code, _ = self.ask('/api/update/run', json.dumps({'publish': publish}))
        self.assertEqual(code, 200)
        self.wait()
        return self.ask('/api/update/state')[1]['run'], json.loads((self.dir/'args.json').read_text())

    def files(self):
        return sorted(p.name for p in (self.dir/'Data').glob('projects*'))

    def test_page_opens_with_the_site_style(self):
        code, text = self.ask('/update')
        self.assertEqual(code, 200)
        self.assertIn('--green', text)
        self.assertNotIn('@@', text)

    def test_other_websites_cannot_start_a_run(self):
        for change in ({'Origin': 'https://example.com'}, {'Origin': None}, {'X_Milestone': None}, {'Host': 'example.com'}):
            self.assertEqual(self.ask('/api/update/run', '{"publish":true}', **change)[0], 403, change)
        self.assertEqual(self.ask('/api/update/state', Host='example.com')[0], 403)
        self.assertIsNone(up.UPDATER.run)

    def test_private_files_stay_closed(self):
        for path in ('/Data/milestone.db', '/Demo/update_server.py', '/HANDOFF.md', '/update/../serve.py'):
            self.assertEqual(self.ask(path)[0], 404, path)

    def test_bad_files_are_refused(self):
        for body, word in ((b'\xff\xfe\x00\x01', 'could not be read'), (b'', 'empty'), (b'a,b\n1,2\n', 'Missing columns'), (HEAD.encode(), 'no projects')):
            code, got = self.ask('/api/update/file?name=projects-2026-12-01.csv', body)
            self.assertEqual(code, 409)
            self.assertIn(word, got['error'])
        self.assertIn('not a real day', self.ask('/api/update/file?name=p-2026-02-30.csv', GOOD.encode())[1]['error'])
        self.assertIn('future', self.ask('/api/update/file?name=p-2099-01-01.csv', GOOD.encode())[1]['error'])
        self.assertEqual(self.files(), [])

    def test_a_file_over_the_limit_is_refused_before_it_is_read(self):
        code, got = self.ask('/api/update/file?name=projects-2026-12-01.csv', b'', Content_Length=str(up.LIMIT+1))
        self.assertEqual(code, 413)
        self.assertIn('too large', got['error'])
        self.assertLessEqual(up.LIMIT, 50_000_000)

    def test_good_file_joins_data_after_the_run(self):
        code, got = self.ask('/api/update/file?name=../../x.csv&modified=2026-12-01', GOOD.encode())
        self.assertEqual((code, got['file']['projects'], got['file']['partial'], got['file']['taken']), (200, 1, True, '2026-12-01'))
        self.assertEqual(self.files(), [])
        run, args = self.go()
        self.assertEqual((run['outcome'], run['report']), ('published', 'Notes/Run Logs/r.md'))
        self.assertEqual({s['state'] for s in run['steps']}, {'done'})
        self.assertNotIn('--no-publish', args)
        self.assertEqual(self.files(), ['projects-2026-12-01.csv'])

    def test_refused_file_never_joins_data(self):
        self.mode('bad')
        self.ask('/api/update/file?name=projects-2026-12-01.csv', GOOD.encode())
        run, _ = self.go()
        self.assertEqual((run['outcome'], run['steps'][0]['state']), ('stopped', 'stopped'))
        self.assertEqual(self.files(), [])

    def test_practice_run_does_not_publish(self):
        self.assertIn('--no-publish', self.go(False)[1])

    def test_areas_that_run_together_keep_their_own_steps(self):
        run, _ = self.go()
        steps = {(s['group'], s['n']): s for s in run['steps']}
        self.assertEqual((steps['Otherville', '2']['at'], steps['Otherville', '2']['end']), (2, 3))
        self.assertEqual((steps['Testville', '4']['at'], steps['Testville', '4']['end']), (4, 5))
        self.assertEqual((steps['Otherville', '3']['at'], steps['Otherville', '3']['end']), (3, 6))
        self.assertEqual((steps['Testville', '5']['end'], steps['Otherville', '5']['end']), (7, 9))
        self.assertEqual([k for k, s in steps.items() if s['checks']], [('Testville', '3'), ('', '1')][::-1])

    def test_one_failed_area_is_marked_and_the_other_is_done(self):
        self.mode('one bad')
        run, _ = self.go()
        state = {(s['group'], s['n']): s['state'] for s in run['steps']}
        self.assertEqual((run['outcome'], state['Otherville', '5'], state['Testville', '5'], state['', '6']), ('stopped', 'stopped', 'done', 'waiting'))

    def test_crash_is_shown(self):
        self.mode('crash')
        run, _ = self.go()
        self.assertEqual(run['outcome'], 'stopped')
        self.assertIn('broken', run['result'])

    def test_only_one_run_at_a_time(self):
        self.mode('slow')
        self.assertEqual(self.ask('/api/update/run', '{"publish":false}')[0], 200)
        self.assertEqual(self.ask('/api/update/run', '{"publish":false}')[0], 409)
        self.assertEqual(self.ask('/api/update/file?name=a', GOOD.encode())[0], 409)

    def test_every_new_location_needs_an_answer(self):
        self.mode('ok')
        db = sqlite3.connect(self.dir/'Data'/'milestone.db')
        db.execute("insert into snapshots values('2026-11-01','f',2,'')")
        for n in (1, 2):
            db.execute("insert into projects(number,name_en,master,area,taken) values(?,?,?,'Testville','2026-11-01')", (n, f'P{n}', 'Testville' if n == 1 else ''))   # DLD can leave the community blank
            db.execute("insert into positions(number,lon,lat,level) values(?,55.2,25.1,'good')", (n,))
        db.commit()
        db.close()
        site = dict(dates=[{'date': '2026-01-01'}], columns=4, close=dict(file='ms-cl-t-1.jpg', span=173))
        (self.dir/'cache'/'waiting'/'images').mkdir(parents=True)
        (self.dir/'cache'/'waiting'/'images'/'ms-cl-t-1.jpg').write_bytes(b'picture')
        (self.dir/'cache'/'waiting'/'community-t.json').write_text(json.dumps(dict(photos={'sites': {'t-1': site}}, projects=[dict(id='t-1', number=1, name='P1', kind='Apartments', status='ACTIVE', percent=1, start='', point=[55.2, 25.1])])))
        self.assertEqual([bool(p['photo']) for p in self.ask('/api/update/state')[1]['places']], [True, False])
        for lat, shown in ((25.103, False), (25.1, True)):   # a photo of a point that has since moved is not offered
            db = sqlite3.connect(self.dir/'Data'/'milestone.db')
            db.execute('update positions set lat=? where number=1', (lat,))
            db.commit()
            db.close()
            self.assertEqual(bool(self.ask('/api/update/state')[1]['places'][0]['photo']), shown)
        self.assertEqual(self.ask('/update/waiting/ms-cl-t-1.jpg')[1], 'picture')
        self.assertEqual(self.ask('/update/waiting/ms-other.jpg')[0], 404)
        self.assertEqual(self.ask('/update/waiting/ms-cl-t-1.jpg', Host='example.com')[0], 403)
        look = self.ask('/api/update/state')[1]['look']
        self.assertEqual(self.ask('/api/update/publish', json.dumps(dict(fine=[1], hold=[2], look='old')))[0], 409)
        for bad in ({'fine': [1], 'hold': []}, {'fine': [1, 2], 'hold': []}, {'fine': [1], 'hold': [1, 2]}, {'fine': [1], 'hold': [2, 3]}):
            self.assertEqual(self.ask('/api/update/publish', json.dumps(dict(bad, look=look)))[0], 409, bad)
        self.assertEqual(self.ask('/api/update/publish', json.dumps(dict(fine=['1;x'], hold=[2], look=look)))[0], 400)
        self.assertEqual(self.ask('/api/update/publish', json.dumps(dict(fine=[1], hold=[2], look=look)))[0], 200)
        self.wait()
        self.assertEqual(json.loads((self.dir/'args.json').read_text())[-4:], ['--looked', look, '--hold', '2'])

    def test_two_pipelines_cannot_run_together(self):
        first = sqlite3.connect(self.dir/'cache'/'run-lock.db')
        first.execute('begin exclusive')
        was = sys.argv
        sys.argv = ['x', '--cache', str(self.dir/'cache')]
        try:
            with self.assertRaises(SystemExit) as why:
                run_pipeline.main()
            self.assertIn('already running', str(why.exception))
        finally:
            sys.argv = was
            first.close()


if __name__ == '__main__':
    unittest.main(verbosity=1)
