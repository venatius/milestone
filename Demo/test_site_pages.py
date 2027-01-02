"""Tests for the page code, the packed page data, the small pictures and the local server.

    python -X utf8 Demo/test_site_pages.py
Needs no database and no photos. The tests that run page code need Node and are skipped without it.
"""
import gzip, http.client, json, os, re, shutil, subprocess, sys, tempfile, threading, unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build_site as site
import serve

NODE = shutil.which('node')
DATA = site.gather()   # everything on the page, before it is packed
REGISTRY = json.loads((site.PROJECT/'Data'/'dubai-registry.json').read_text(encoding='utf-8'))

# Just enough of a browser to load the numbered files up to the page functions
BROWSER = '''
const store = {}, noop = () => {};
globalThis.localStorage = { getItem: (k) => store[k] ?? null, setItem: (k, v) => (store[k] = v) };
globalThis.addEventListener = noop;
globalThis.location = { hash: '', hostname: 'localhost' };
globalThis.history = { state: null, replaceState(s, t, u) { if (u) location.hash = u; } };
globalThis.document = { getElementById: (id) => ({ textContent: id === 'evidence' ? INPUT.page : '' }), documentElement: { classList: { toggle: noop } }, addEventListener: noop, querySelectorAll: () => [] };
globalThis.window = globalThis;
if (INPUT.registry) window.DUBAI = INPUT.registry;
if (INPUT.saved) store['ms-watch'] = JSON.stringify(INPUT.saved);
'''


def node(code, **given):
    """Run page code in Node and return what it prints as JSON. The input goes through a file, because it is large."""
    with tempfile.TemporaryDirectory() as box:
        box = Path(box); (box/'in.json').write_text(json.dumps(given), encoding='utf-8')
        (box/'t.js').write_text("const INPUT = JSON.parse(require('fs').readFileSync(__dirname + '/in.json', 'utf8'));\n"+code, encoding='utf-8')
        r = subprocess.run([NODE, str(box/'t.js')], capture_output=True, text=True, encoding='utf-8')
    if r.returncode: raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


def page_code(*names): return '\n'.join((site.ROOT/'site'/f'{n}.js').read_text(encoding='utf-8') for n in names)


def run(expression, saved=None, page=None, registry=REGISTRY):
    text = json.dumps(site.pack(dict(page or DATA, features=[], pictures=dict(places={}, stories=[]))))
    return node(BROWSER+page_code('00-unpack', '01-data', '02-lists', '05-places')+f'\nconsole.log(JSON.stringify({expression} ?? null));', page=text, registry=registry, saved=saved)


@unittest.skipUnless(NODE, 'needs Node')
class Packed(unittest.TestCase):
    def test_the_page_gets_back_every_value(self):
        got = node(page_code('00-unpack')+'\nconsole.log(JSON.stringify(unpack(INPUT.page)));', page=site.pack(DATA))
        self.assertEqual(got['signals'], json.loads(json.dumps(DATA['signals'])))
        team = {p['id']: p['events'] for p in DATA['projects']}
        for p, q in zip(DATA['projects'], got['projects'], strict=True):
            events = q.pop('events'); self.assertTrue(all(e in events for e in team[p['id']]), p['id'])
            self.assertEqual(events, sorted(events, key=lambda e: e['date'] or '0'), p['id'])
            want = {k: v for k, v in json.loads(json.dumps(p)).items() if k != 'events'}
            if want['frames']:
                want['frames'].pop('zoom')
                want['frames']['dates'] = [{k: d.get(k) for k in ('date', 'provider', 'satellite', 'url')} for d in want['frames']['dates']]
            self.assertEqual(q, want, p['id'])
        same = set(DATA)-{'signals', 'projects', 'thumbs'}
        self.assertEqual({k: got[k] for k in same}, json.loads(json.dumps({k: DATA[k] for k in same})))

    def test_a_value_that_would_be_rounded_stops(self):
        bad = dict(DATA, signals={'x': dict(radar=[[-7.345, -9]], optical=[None])})
        with self.assertRaises(SystemExit): site.pack(bad)

    def test_registry_dates_become_events(self):
        self.assertEqual(run("registryEvents({number: 1, status: 'NOT_STARTED', percent: 24.77, start: '2024-01-02', completed: '', snap: '2026-11-01'}).map((e) => [e.date, e.text])"),
                         [['2024-01-02', 'Project start recorded by the Dubai Land Department.'], ['2026-11-01', 'Status not started, 24.77% reported.']])
        self.assertEqual(run("registryEvents({number: 1, status: 'FINISHED', percent: 100, start: '2020-01-02', completed: '2024-05-06', snap: '2026-11-01'}).map((e) => [e.date, e.title])"),
                         [['2020-01-02', 'Registry start date'], ['2024-05-06', 'Registry completion date'], ['2026-11-01', 'Registry snapshot']])


@unittest.skipUnless(NODE, 'needs Node')
class Search(unittest.TestCase):
    def names(self, q, **filters): return run(f"(({{list, close}}) => [close, list.map((p) => p.name)])(search(P, {json.dumps(dict(filters, q=q))}))")

    def test_spaces_order_case_and_accents_do_not_matter(self):
        self.assertIn('Binghatti Skyhall', self.names('sky hall')[1])
        self.assertIn('Orchid by Azizi', self.names('AZIZI  orchid!')[1])
        self.assertEqual(run("[plainText('Café-Résidence'), plainText('أبراج  الفُرجان')]"), ['cafe residence', 'ابراج الفرجان'])

    def test_one_typo_is_allowed_only_when_nothing_matches(self):
        close, names = self.names('binghati'); self.assertTrue(close); self.assertTrue(any('Binghatti' in n for n in names))
        self.assertFalse(self.names('binghatti')[0])
        self.assertEqual(run("['azizi', 'aziz', 'azizzi', 'aizzi', 'azuzi', 'aabzi'].map((x) => oneTypo('azizi', x))"), [True, True, True, True, True, False])

    def test_a_number_finds_its_project_first(self): self.assertEqual(run("search(P, {q: '1513'}).list[0].number"), 1513)

    def test_the_words_around_a_number_are_ignored(self):
        self.assertEqual(run("['project 3504', 'DLD 3504', 'DLD project no. 3504'].map((q) => search(P, {q}).list[0].number)"), [3504]*3)
        self.assertTrue(run("search(P, {q: 'project one'}).list.every((p) => plainText(p.name + p.area + p.developer + p.developerRecord).includes('one'))"))

    def test_arabic_and_the_registered_developer_are_searched(self):
        p = next(p for p in DATA['projects'] if p['arabic'] and p.get('developerRecord') and p['id'].startswith('af-'))
        self.assertIn(p['name'], self.names(p['arabic'])[1]); self.assertIn(p['name'], self.names(p['developerRecord'])[1])

    def test_a_name_that_is_not_there_gets_a_suggestion(self):
        self.assertEqual(self.names('bingoti hall')[1], []); self.assertTrue(any('inghatti' in x for x in run("suggestions('bingoti hall')")))

    def test_the_overdue_filter_uses_each_records_own_date(self):
        due = {r[0] for r in REGISTRY['rows'] if r[4] == 'ACTIVE' and r[7] and r[7] < r[18]}
        self.assertEqual(set(run("search(REG, {status: 'LATE'}).list.map((p) => p.number)")), due)

    def test_filters_live_in_the_address(self):
        self.assertEqual(run("(location.hash = '#/projects?q=x', writeQuery({q: 'a & b', status: 'LATE', kind: ''}), [location.hash, readQuery(['q', 'status', 'kind'])])"),
                         ['#/projects?q=a+%26+b&status=LATE', dict(q='a & b', status='LATE', kind='')])


@unittest.skipUnless(NODE, 'needs Node')
class Records(unittest.TestCase):
    def test_every_registry_project_is_counted_once(self): self.assertEqual(run('REG.length'), len(REGISTRY['rows']))

    def test_old_addresses_and_saved_projects_still_work(self):
        self.assertEqual(run("[findProject('d-2395')?.id, findProject('af-2395')?.id, findProject('__proto__')?.id, findProject('d-999999')?.id]"), ['af-2395', 'af-2395', None, None])
        self.assertEqual(run('[...saved]', saved=['d-2395', 'gone-1']), ['af-2395', 'gone-1'])

    def test_a_status_is_never_guessed(self):
        said = run("[{status: 'ON_HOLD'}, {status: 'constructor'}, {status: 'ACTIVE', percent: 0}, {status: 'ACTIVE', percent: null}, {status: 'ACTIVE', percent: 3}].map((p) => st(p)[0])")
        self.assertEqual(said, ['ON_HOLD', 'constructor', 'Active, no progress reported', 'Active, no progress reported', 'Under construction'])
        self.assertEqual(run("stat({status: '<b>'})").count('<b>'), 0)

    def test_the_page_opens_without_the_registry_file(self):
        self.assertEqual(run('REG.length', registry=None), sum(1 for p in DATA['projects'] if p['number']))

    def test_names_in_latin_letters_come_first(self):
        self.assertEqual(run("[{name: 'برج'}, {name: 'Zed'}, {name: 'Tower 10'}, {name: 'Tower 9'}].sort(byName).map((p) => p.name)"), ['Tower 9', 'Tower 10', 'Zed', 'برج'])


class Build(unittest.TestCase):
    def test_a_scene_is_counted_once(self):
        shot = lambda i, d: dict(scene=i, date=d)
        areas = [{'a': dict(s1={'m': shot('r1', '2017-02-27')}, s2={'m': shot('o1', '2016-01-20')})}, {'b': dict(s1={'m': shot('r1', '2017-02-27')}, s2={'m': shot('o2', '2026-12-13')})}]
        self.assertEqual(site.count_scenes(areas), dict(radar=1, optical=2, radarFrom='2017-02', opticalFrom='2016-01', to='2026-12'))

    def test_page_data_cannot_end_its_script(self):
        """A project name with </script> in it must stay text."""
        data = json.loads(json.dumps(DATA)); data['projects'][0]['name'] = '</script><script>alert(1)</script>'
        with tempfile.TemporaryDirectory() as box, mock.patch.object(site, 'gather', lambda *a: data), mock.patch.object(sys, 'argv', ['build_site.py', '--no-photos', '--out', str(Path(box)/'demo.html')]), mock.patch('builtins.print'):
            site.main(); page = (Path(box)/'demo.html').read_text(encoding='utf-8')
        found = re.search(r'<script id="evidence" type="application/json">(.*?)</script>', page, re.S)[1]
        self.assertNotIn('<', found); self.assertEqual(json.loads(found)['projects'][0]['name'], data['projects'][0]['name'])
        self.assertNotIn('ms-hr-', re.sub(r'"file":"ms-hr-[^"]*"', '', page)); self.assertNotIn('@@', page)

    def test_a_stronger_echo_after_the_start_is_a_rise(self):
        months = [f'{y}-{m:02}' for y in range(2017, 2025) for m in range(1, 13)]; start = months.index('2019-01')
        projects = [dict(id=str(i), kind='Apartments', status='FINISHED', point=[55, 25], start='2019-01-15') for i in range(8)]
        signals = {p['id']: dict(radar=[[-12, -20] if i < start else [-7, -15] for i in range(len(months))]) for p in projects}
        got = site.aligned(projects, signals, months); at = dict(zip(got['month'], got['med']))
        self.assertEqual((at[-6], at[24]), (0, 5)); self.assertIn('+5.0 dB after 2 years', got['text'])

    def test_too_few_projects_make_no_pattern(self): self.assertIsNone(site.aligned([], {}, ['2020-01']))

    def test_the_walk_through_matches_its_pictures(self):
        """The words name a month, so each picture must be from that month, with photos and without."""
        for photos in (True, False):
            for (where, _, src) in site.cuts(DATA, photos):
                if where[0] == 'stories':
                    self.assertIn(site.datetime.date.fromisoformat(src['date']).strftime('%B %Y'), site.STORIES[where[1]]['shows'])
        P = {p['id']: p for p in DATA['projects']}
        late = [s['id'] for s in site.STORIES if P[s['id']]['status'] == 'ACTIVE' and P[s['id']]['due'] < (P[s['id']].get('snap') or DATA['snapshot'])]
        self.assertEqual(late, [])   # nobody's late project is made an example

    def test_an_old_small_picture_is_not_used_for_a_newer_photo(self):
        with tempfile.TemporaryDirectory() as box:
            folder = Path(box)/'Images'/'Satellite'; folder.mkdir(parents=True); origin = folder/'ms-map-business-bay.jpg'; origin.write_bytes(b'one')
            src = next(s for w, _, s in site.cuts(DATA, True) if w == ('hero',)); (folder/'ms-cover-hero.jpg').write_bytes(b'..'+site.cut_note(src, origin))
            def hero(): d = dict(DATA, thumbs={k: dict(v) for k, v in DATA['thumbs'].items()}); site.pictures(d, True); return d['pictures']['hero']['file']
            with mock.patch.object(site, 'PROJECT', Path(box)):
                self.assertEqual(hero(), 'ms-cover-hero.jpg')
                origin.write_bytes(b'newer'); self.assertEqual(hero(), 'ms-map-business-bay.jpg')

    def test_the_stage_result_on_the_sources_page_matches_its_readme(self):
        page, readme = page_code('09-compare-dld'), (site.PROJECT/'features'/'stages'/'README.md').read_text(encoding='utf-8')
        for words in ('71 of 87', '58 of 87', '3 of 16'): self.assertIn(words, page); self.assertIn(words, readme)


class Server(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory(); self.addCleanup(box.cleanup); self.dir = Path(box.name)
        (self.dir/'Images'/'Satellite').mkdir(parents=True); (self.dir/'Images'/'Satellite'/'ms-a.jpg').write_bytes(b'jpeg'); (self.dir/'secret.txt').write_text('x')
        (self.dir/'demo.html').write_text('<p>'+'home '*500, encoding='utf-8'); (self.dir/'demo-dubai.js').write_text('window.DUBAI={}', encoding='utf-8')
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), type('Quiet', (serve.Handler,), dict(log_message=lambda *a: None, root=self.dir)))
        threading.Thread(target=self.server.serve_forever, args=(.02,), daemon=True).start()
        self.addCleanup(self.server.server_close); self.addCleanup(self.server.shutdown)

    def ask(self, path, method='GET', **headers):
        c = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=10); c.request(method, path, headers={k.replace('_', '-'): v for k, v in headers.items()})
        r = c.getresponse(); body = r.read(); c.close(); return r.status, r.headers, body

    def test_a_page_is_small_and_can_be_kept(self):
        code, head, body = self.ask('/', Accept_Encoding='gzip, br'); raw = (self.dir/'demo.html').read_bytes()
        self.assertEqual((code, head['Content-Encoding'], head['Vary'], head['Cache-Control']), (200, 'gzip', 'Accept-Encoding', 'no-cache')); self.assertEqual(gzip.decompress(body), raw)
        self.assertEqual(self.ask('/', Accept_Encoding='gzip', If_None_Match=head['ETag'])[0], 304)
        code, plain, body = self.ask('/demo.html', Accept_Encoding='gzip;q=0'); self.assertIsNone(plain['Content-Encoding']); self.assertEqual(body, raw); self.assertNotEqual(plain['ETag'], head['ETag'])

    def test_a_new_build_is_served_at_once(self):
        tag = self.ask('/', Accept_Encoding='gzip')[1]['ETag']; (self.dir/'demo.html').write_text('new'); os.utime(self.dir/'demo.html', (1, 1))
        code, _, body = self.ask('/', Accept_Encoding='gzip', If_None_Match=tag); self.assertEqual((code, gzip.decompress(body)), (200, b'new'))

    def test_head_has_no_body(self): self.assertEqual(self.ask('/', 'HEAD')[2], b'')

    def test_a_photo_can_be_kept(self):
        code, head, body = self.ask('/Images/Satellite/ms-a.jpg'); self.assertEqual((code, head['Cache-Control'], body), (200, 'no-cache', b'jpeg'))
        self.assertEqual(self.ask('/Images/Satellite/ms-a.jpg', If_Modified_Since=head['Last-Modified'])[0], 304)

    def test_the_icon_is_inside_the_page(self): self.assertEqual(self.ask('/favicon.ico')[0], 204)

    def test_nothing_else_can_be_reached(self):
        for path in ('/secret.txt', '/Images/Satellite/', '/Images/Satellite/../../secret.txt', '/Images/Satellite/ms-a.jpg%0a', '/Demo/serve.py', '//secret.txt'):
            code, head, _ = self.ask(path); self.assertEqual((code, head['Cache-Control']), (404, 'no-store'), path)

    def test_another_websites_name_is_refused(self):
        for path in ('/', '/demo-dubai.js', '/Images/Satellite/ms-a.jpg'): self.assertEqual(self.ask(path, Host='evil.example')[0], 403, path)
        self.assertEqual(self.ask('/', Host=f'localhost:{self.server.server_port}')[0], 200)


if __name__ == '__main__': unittest.main()
