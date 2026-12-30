import collections, copy, html, json, re, shutil, subprocess, unittest
from make import HERE, PROJECT, alerts, developers, load

JUNE, NOV, DEC = '2026-06-15', '2026-11-01', '2026-12-23'
FAM = 'https://famproperties.com/buildings/'
MASTER = 'الفرجان ( ش.ذ.م.م )'


def row(number, status='ACTIVE', end='2027-12-31', taken=NOV):
    """One row of Data/dubai-registry.json. Only the columns the feature uses are filled in."""
    r = [None]*19; r[0], r[4], r[6], r[7], r[13], r[18] = number, status, '2024-01-01', end, 0, taken
    return r


def project(number, developer='Azizi', links=None): return dict(number=number, id=f'x-{number}', name=f'Project {number}', developer=developer, links=[['Page', f'{FAM}{number}']] if links is None else links)
def due(old, new, dates=(JUNE, NOV)): return [*dates, 'due', old, new]


def run(projects, rows, changes=(), **more):
    # project 999 only sets the date of the first saved DLD record
    registry = dict(rows=[*rows, row(999)], changes={'999': [[JUNE, NOV, 'percent', '1', '2']], **dict(changes)}, developer=[MASTER])
    return developers(projects, registry, alerts.alerts(registry)+alerts.passed(registry), **more)


def one(rows, changes=()): return run([project(r[0]) for r in rows], rows, changes)[0][0]


class Developers(unittest.TestCase):
    def test_one_dld_name_does_not_join_two_developers(self):
        out, _ = run([project(1, 'Azizi'), project(2, 'Danube')], [row(1), row(2)])
        self.assertEqual([(d['name'], d['dld_names'], d['project_numbers']) for d in out], [('Azizi', [MASTER], [1]), ('Danube', [MASTER], [2])])

    def test_names_are_joined_only_with_a_source(self):
        inputs = [project(1, 'HMB Homes'), project(2, 'H M B Homes')], [row(1), row(2)]
        self.assertEqual(len(run(*inputs)[0]), 2)
        group = dict(names=['HMB Homes', 'H M B Homes'], show='HMB Homes', source='https://example.com', approved_by='Aayush', approved_on='2026-12-29')
        self.assertEqual([(d['name'], d['matched']) for d in run(*inputs, groups=[group])[0]], [('HMB Homes', 2)])
        for k in group:
            with self.subTest(k), self.assertRaises(SystemExit): run(*inputs, groups=[{**group, k: ''}])
        with self.assertRaises(SystemExit): run(*inputs, groups=[group, group])

    def test_an_unknown_developer_is_left_out(self):
        out, why = run([project(1), project(2, None), project(3, links=[]), project(4, links=[['Map', 'https://www.openstreetmap.org/way/1']]), project(5)], [row(n) for n in range(1, 6)], left_out={5})
        self.assertEqual([d['project_numbers'] for d in out], [[1]])
        self.assertEqual(why, {'no public developer name': 1, 'no source for the name': 2, 'left-out.json': 1})

    def test_the_counts(self):
        d = one([row(1, 'FINISHED'), row(2), row(3, end='2026-10-31'), row(4, 'PENDING'), row(5, 'CANCELLED')])
        self.assertEqual([d[k] for k in ('matched', 'finished', 'under_construction', 'other_status', 'end_date_passed')], [5, 1, 2, 2, 1])
        self.assertEqual([p['number'] for p in d['projects'] if p['end_date_passed']], [3])

    def test_passed_is_measured_against_each_projects_own_dld_record(self):
        d = one([row(1, end='2026-11-30'), row(2, end='2026-11-30', taken=DEC), row(3, end=NOV), row(4, end='2020-01-01', taken='2019-12-31'), row(5, 'FINISHED', '2020-01-01')])
        self.assertEqual([p['number'] for p in d['projects'] if p['end_date_passed']], [2])   # not today's date, not the same day, and never a finished project

    def test_moves(self):
        d = one([row(n) for n in range(1, 5)], {'1': [due('2026-01-01', '2026-01-31')], '2': [due('2026-01-31', '2026-01-01')], '3': [due('', '2026-01-01')]})
        self.assertEqual([p['days_moved'] for p in d['projects']], [30, -30, None, 0])   # a blank date that was filled in is not a move
        self.assertEqual((d['moved_later'], d['moved_earlier'], d['with_history']), (1, 1, 4))

    def test_two_moves_of_one_project_count_once(self):
        d = one([row(1, taken=DEC)], {'1': [due('2026-02-01', '2026-03-01', (NOV, DEC)), due('2026-01-01', '2026-02-01')]})
        self.assertEqual((d['projects'][0]['days_moved'], d['moved_later']), (59, 1))
        d = one([row(1, taken=DEC)], {'1': [due('2026-02-01', '2026-01-01', (NOV, DEC)), due('2026-01-01', '2026-02-01')]})
        self.assertEqual((d['projects'][0]['days_moved'], d['moved_later'], d['moved_earlier']), (0, 0, 0))

    def test_no_history_is_null_and_not_zero(self):
        new = {'1': [[JUNE, NOV, 'new project', None, 'ACTIVE']]}
        d = one([row(1)], new)
        self.assertEqual([d[k] for k in ('with_history', 'moved_later', 'moved_earlier', 'history_from', 'history_to')], [0, None, None, None, None])
        self.assertIsNone(d['projects'][0]['days_moved'])
        d = one([row(1, taken=DEC)], new); self.assertEqual((d['moved_later'], d['history_from'], d['history_to']), (0, NOV, DEC))
        d = one([row(1), row(2, taken=DEC)], new); self.assertEqual((d['with_history'], d['history_from'], d['history_to']), (1, JUNE, DEC))

    def test_old_alerts_stop_the_run(self):
        inputs = load(); inputs['alert_records'] = inputs['alert_records'][1:]
        with self.assertRaises(SystemExit): developers(**inputs)

    def test_news_is_empty(self): self.assertEqual(one([row(1)])['news'], [])


NODE = shutil.which('node')
DRAW = r"""
const [code, cases] = JSON.parse(require('fs').readFileSync(0, 'utf8'));
let draw; const milestone = {show: (name, f) => { if (name === 'developers') draw = f; }};
eval(code);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const tools = {esc, num: n => Number(n).toLocaleString('en-GB'), day: d => d};
console.log(JSON.stringify(cases.map(([record, number]) => { const box = {}; draw(box, [record], {number}, tools); return box.innerHTML; })));
"""


def draw(cases):
    """What page.js puts on the page for each (developer, project number)."""
    r = subprocess.run([NODE, '-e', DRAW], input=json.dumps([(HERE/'page.js').read_text(encoding='utf-8'), cases]), capture_output=True, text=True, encoding='utf-8')
    if r.returncode: raise AssertionError(r.stderr)
    return json.loads(r.stdout)


def words(page):
    """The words a visitor reads, without the styles."""
    page = re.sub(r'<style>.*?</style>', '', page, flags=re.S)
    page = re.sub(r'<span class="dr-date">(.*?)</span>', r'\1', page)
    page = re.sub(r'</?a[^>]*>', '', page)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', page))).strip()


def bar(page):
    """The colours of the bar, one for each project, and its label for screen readers."""
    label, inside = re.search(r'<div class="dr-bar" role="img" aria-label="([^"]*)">(.*?)</div>', page).groups()
    return [COLOURS[c] for c in re.findall(r'--c:(#\w+)', inside)], label


COLOURS = {'#17695a': 'finished', '#d97706': 'building', '#1c2b27': 'passed', '#6b7280': 'other'}
SCOPE = "Only projects in the nine areas we mapped in full whose public page names this developer. This is not the developer's full record."
def show(record): return words(draw([(record, record['project_numbers'][0])])[0])


@unittest.skipUnless(NODE, 'needs Node to run page.js')
class Page(unittest.TestCase):
    def test_a_developer_with_two_projects(self):
        self.assertEqual(show(one([row(1, 'FINISHED', ''), row(2)])),
                         f'Azizi 2 projects matched. {SCOPE} 1 Finished 1 Under construction '
                         "The 1 project under construction is not past its planned end date in the DLD records. No end dates moved between DLD's June and November 2026 records. See the 2 projects "
                         'Project 2 Under construction · Planned for Dec 2027 Project 1 (this project) Finished · no end date in the DLD record '
                         "DLD records of 1 November 2026. DLD dates may be out of date. Developer name from this project's public page.")

    def test_one_project_has_one_sentence(self):
        self.assertEqual(show(one([row(1)])), f"Azizi This is the only project we could match to Azizi. {SCOPE} Developer name from this project's public page.")

    def test_what_we_matched_is_said_in_normal_text_above_the_numbers(self):
        for rows in ([row(1)], [row(1), row(2)]):
            page = draw([(one(rows), 1)])[0]; line = re.search(r'<p class="dr-sub">(.*?)</p>', page).group(1)
            self.assertTrue(line.endswith(SCOPE)); self.assertEqual(page.count(SCOPE), 1); self.assertNotIn('There may be others', page)
            self.assertRegex(page, r'\.dr-sub\{margin-top:8px\}')   # no size of its own, so it has the card's normal text size
            if len(rows) > 1: self.assertLess(page.index(SCOPE), page.index('<div class="dr-nums">'))

    def test_the_numbers_keep_their_order_and_the_third_hides_at_zero(self):
        self.assertIn(SCOPE+' 0 Finished 2 Under construction 1 Of those 2, past planned end date No end dates moved between', show(one([row(1, end='2026-10-31'), row(2)])))
        self.assertIn(SCOPE+' 2 Finished 0 Under construction No end dates moved between', show(one([row(1, 'FINISHED'), row(2, 'FINISHED')])))
        self.assertNotIn('Of those', show(one([row(1), row(2)])))

    def test_no_passed_dates_is_said_only_of_projects_under_construction(self):
        old = row(9, 'FINISHED', '2020-01-01'); line = 'past its planned end date in the DLD records. No end dates moved between'
        self.assertIn('None of the 2 under construction is '+line, show(one([row(1), row(2), old])))
        self.assertIn('The 1 project under construction is not '+line, show(one([row(1), old])))
        for rows in ([old, row(1, 'FINISHED')], [row(1, end='2026-10-31'), row(2)]):   # none under construction, one has passed
            self.assertNotRegex(show(one(rows)), 'past its planned|None of')

    def test_a_missing_end_date_is_said(self):
        old, blank, moved = row(9, 'FINISHED', '2020-01-01'), [row(n, end='') for n in (1, 2)], ' No end dates moved between'
        self.assertIn('None of the 2 under construction is past its planned end date in the DLD records. 1 has no end date.'+moved, show(one([blank[0], row(3)])))
        self.assertIn('None of the 3 under construction is past its planned end date in the DLD records. 2 have no end date.'+moved, show(one([*blank, row(3)])))
        self.assertIn('None of the 2 under construction has a planned end date in the DLD records.'+moved, show(one(blank)))
        self.assertIn('The 1 project under construction has no planned end date in the DLD records.'+moved, show(one([blank[0], old])))

    def test_the_bar_has_one_piece_for_each_project(self):
        d = one([row(1, 'PENDING'), row(2, end='2026-10-31'), row(3), row(4, 'FINISHED'), row(5)]); page = draw([(d, 1)])[0]
        self.assertEqual(bar(page), (['finished', 'building', 'building', 'passed', 'other'], '5 projects: 1 finished, 2 under construction, 1 under construction and past the planned end date, 1 other'))
        keys = re.findall(r'class="dr-key" style="--c:(#\w+)"', page); self.assertEqual([COLOURS[c] for c in keys], ['finished', 'building', 'passed', 'other'])
        self.assertEqual(bar(draw([(one([row(1), row(2)]), 1)])[0]), (['building', 'building'], '2 projects: 0 finished, 2 under construction'))

    def test_dates_in_the_list(self):
        said = show(one([row(1, end='2026-08-31'), row(2, end='2027-09-30'), row(3, 'FINISHED', '2023-06-30'), row(4, 'CONDITIONAL_ACTIVATING', '2026-03-31'), row(5, 'PENDING', '')]))
        for line in ('Project 1 (this project) Under construction · Was planned for Aug 2026', 'Project 2 Under construction · Planned for Sep 2027', 'Project 3 Finished · Planned for Jun 2023',
                     'Project 4 Conditional activation · Planned for Mar 2026', 'Project 5 Pending · no end date in the DLD record'):
            with self.subTest(line): self.assertIn(line, said)

    def test_the_list_is_closed(self): self.assertIn('<details><summary>', draw([(one([row(1), row(2)]), 1)])[0])

    def test_no_history(self):
        new = {n: [[JUNE, NOV, 'new project', None, 'ACTIVE']] for n in '12'}; line = 'Date changes are not known yet, because we have only one DLD record of each project. See'
        said = show(one([row(1), row(2)], new)); self.assertIn('None of the 2 under construction is past its planned end date in the DLD records. '+line, said); self.assertNotIn('moved', said)
        said = show(one([row(1, end='2026-10-31'), row(2)], new)); self.assertIn(line, said); self.assertNotIn('is past its', said)

    def test_moved_dates(self):
        later, earlier = [due('2026-12-31', '2027-12-31')], [due('2027-12-31', '2026-12-31')]
        self.assertIn("1 planned end date moved 1 year later (Project 1) between DLD's June and November 2026 records.", show(one([row(1), row(2)], {'1': later})))
        self.assertIn("2 planned end dates moved (1 later, 1 earlier) between DLD's", show(one([row(1), row(2)], {'1': later, '2': earlier})))
        self.assertIn("2 planned end dates moved (2 later) between DLD's", show(one([row(1), row(2)], {'1': later, '2': later})))

    def test_the_records_compared_are_the_developers_own(self):
        new = {n: [[JUNE, NOV, 'new project', None, 'ACTIVE']] for n in '12'}
        self.assertIn("between DLD's November and December 2026 records. See", show(one([row(1, taken=DEC), row(2, taken=DEC)], new)))
        said = show(one([row(1), row(2, taken=DEC)])); self.assertIn("between DLD's June and December 2026 records. See", said)
        self.assertIn('DLD records dated 1 November 2026 to 23 December 2026. Not every project is in every record. DLD dates may be out of date.', said)
        self.assertIn('We could compare 2 of the 3 projects.', show(one([row(1), row(2), row(3)], {'1': new['1']})))

    def test_records_from_one_month_or_two_years(self):
        d = one([row(1), row(2)])
        self.assertIn("DLD's 3 December 2026 and 23 December 2026 records", show(dict(d, history_from='2026-12-03', history_to=DEC)))
        self.assertIn("DLD's December 2026 and January 2027 records", show(dict(d, history_from=DEC, history_to='2027-01-08')))

    def test_other_statuses(self): self.assertIn('2 pending, 1 cancelled. No end dates moved between', show(one([row(1, 'PENDING'), row(2, 'PENDING'), row(3, 'CANCELLED')])))

    def test_text_is_made_safe(self):
        for n in (1, 2):
            d = one([row(i) for i in range(1, n+1)], {'1': [due('2026-12-31', '2027-12-31')]}); d['name'] = '<img src=x>'
            for p in d['projects']: p.update(name='<b>x', status='<i>x', name_source=FAM+'"><u>')
            page = draw([(d, 1)])[0]
            for bad in ('<img', '<b>x', '<i>x', '<u>'): self.assertNotIn(bad, page)


class RealData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = load(); cls.before = copy.deepcopy(cls.inputs); cls.out, _ = developers(**cls.inputs)

    def test_the_saved_file_is_up_to_date_and_runs_repeat(self):
        saved = json.loads((PROJECT/'Data'/'feature-developers.json').read_text(encoding='utf-8'))
        self.assertEqual(saved['developers'], self.out); self.assertEqual(developers(**self.inputs)[0], self.out); self.assertEqual(self.inputs, self.before)

    def test_every_project_has_one_developer_and_a_source(self):
        numbers = [n for d in self.out for n in d['project_numbers']]
        self.assertEqual(len(numbers), len(set(numbers))); self.assertFalse(self.inputs['left_out'] & set(numbers))
        self.assertTrue(all(p['name_source'].startswith('https://famproperties.com/') for d in self.out for p in d['projects']))

    def test_the_counts_match_the_dld_records_and_alerts(self):
        rows = {r[0]: r for r in self.inputs['registry']['rows']}
        passed = {a['number'] for a in self.inputs['alert_records'] if a['change'] == 'end date passed'}
        for d in self.out:
            with self.subTest(d['name']):
                status = collections.Counter(rows[n][4] for n in d['project_numbers'])
                self.assertEqual((d['matched'], d['finished'], d['under_construction']), (len(d['project_numbers']), status['FINISHED'], status['ACTIVE']))
                self.assertEqual(d['finished']+d['under_construction']+d['other_status'], d['matched']); self.assertEqual(d['end_date_passed'], len(passed & set(d['project_numbers'])))
                self.assertEqual(d['moved_later'] is None, d['with_history'] == 0)

    @unittest.skipUnless(NODE, 'needs Node to run page.js')
    def test_every_page_reads_properly(self):
        cases = [(d, n) for d in self.out for n in d['project_numbers']]
        for (d, n), page in zip(cases, draw(cases)):
            with self.subTest(n):
                said = words(page)
                self.assertNotRegex(said, r'(?i)null|undefined|NaN|Invalid|\bbuilder\b|all projects|score|rating|on time|\blate\b|delay|stall|fraud|since|registered under|\bdue\b|dates have passed')
                if d['matched'] == 1: self.assertIn(f"This is the only project we could match to {d['name']}. {SCOPE}", said); continue
                self.assertIn(f"{d['matched']} projects matched. {SCOPE}", said); self.assertEqual(said.count('(this project)'), 1)
                self.assertRegex(said, r'See the .*DLD records (of|dated) \d{1,2} [A-Z][a-z]+ \d{4}.*DLD dates may be out of date\. Developer name from')   # under the list
                pieces = collections.Counter(bar(page)[0])
                self.assertEqual([pieces[k] for k in ('finished', 'building', 'passed', 'other')], [d['finished'], d['under_construction']-d['end_date_passed'], d['end_date_passed'], d['other_status']])
                self.assertEqual(said.count('Was planned for'), d['end_date_passed']); self.assertEqual('Of those' in said, d['end_date_passed'] > 0)

    def test_the_dld_name_is_still_in_each_projects_own_record(self):
        """The list no longer shows it, so the DLD record section must."""
        self.assertIn("fact('Registered developer', p.developerRecord", (PROJECT/'Demo'/'site'/'07-project.js').read_text(encoding='utf-8'))
        names = {p['number']: p['developerRecord'] for p in self.inputs['projects']}
        for d in self.out:
            for p in d['projects']: self.assertEqual(names[p['number']], p['registered_under'])


if __name__ == '__main__': unittest.main()
