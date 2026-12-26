import copy, datetime, html, json, re, shutil, subprocess, unittest
from pathlib import Path
from make import HERE, PROJECT, alert, alerts, status_name

JUNE, NOV, DEC = '2026-06-15', '2026-11-01', '2026-12-23'


def due(old, new, start='2024-01-01'): return alert('7', [JUNE, NOV, 'due', old, new], start)
def status(old, new): return alert('7', [JUNE, NOV, 'status', old, new], '2024-01-01')


def registry():
    def row(number, start): return [number, 'Name', '', 'Apartments', 'ACTIVE', 10, start, '2027-01-31']
    return dict(rows=[row(9, '2024-01-01'), row(7, '2024-01-01')], changes={
        '9': [[JUNE, NOV, 'percent', 1, 2], [JUNE, NOV, 'start', '2023-01-01', '2024-01-01'], [JUNE, NOV, 'completed', '', '2026-10-01'], [JUNE, NOV, 'new project', None, 'ACTIVE']],
        '7': [[JUNE, NOV, 'status', 'PENDING', 'NOT_STARTED'], [JUNE, NOV, 'due', '2026-12-31', '2027-01-31'], [NOV, DEC, 'status', 'NOT_STARTED', 'ACTIVE']]})


class Alerts(unittest.TestCase):
    def test_a_later_date(self):
        self.assertEqual(due('2026-12-31', '2027-01-31'), dict(number=7, change='end date', old='2026-12-31', new='2027-01-31', days_moved=31, date=NOV, previous_date=JUNE,
                                                              source='Dubai Land Department (DLD) project records', needs_checking=False))

    def test_an_earlier_date(self):
        a = due('2027-01-31', '2026-12-31'); self.assertEqual((a['days_moved'], a['needs_checking']), (-31, False))

    def test_a_blank_date_is_null_and_not_guessed(self):
        for old, new in (('', '2027-01-31'), ('2027-01-31', ''), (None, '2027-01-31'), ('2027-01-31', None)):
            with self.subTest(old=old, new=new):
                a = due(old, new); self.assertEqual((a['old'], a['new'], a['days_moved'], a['needs_checking']), (old or None, new or None, None, True))

    def test_a_year_or_more_is_very_large(self):
        for new, days, check in (('2026-12-31', 364, False), ('2027-01-01', 365, True)):
            with self.subTest(days=days):
                a = due('2026-01-01', new); self.assertEqual((a['days_moved'], a['needs_checking']), (days, check))
                a = due(new, '2026-01-01'); self.assertEqual((a['days_moved'], a['needs_checking']), (-days, check))

    def test_an_end_date_not_after_the_start_date_is_marked(self):
        for start, check in (('2027-01-30', False), ('2027-01-31', True), ('2027-02-01', True), ('', False), (None, False)):
            with self.subTest(start=start): self.assertIs(due('2026-12-31', '2027-01-31', start)['needs_checking'], check)

    def test_a_usual_status_change_is_in_plain_english(self):
        a = status('NOT_STARTED', 'ACTIVE')
        self.assertEqual((a['change'], a['old'], a['new'], a['days_moved'], a['needs_checking']), ('status', 'Not started', 'Under construction', None, False))
        self.assertFalse(status('PENDING', 'NOT_STARTED')['needs_checking'])

    def test_an_unusual_status_change_is_marked(self):
        for old, new in (('ACTIVE', 'FRIEZED'), ('PENDING', 'FINISHED'), ('FINISHED', 'ACTIVE'), ('ACTIVE', 'CANCELLED'), ('ACTIVE', 'NEW_CODE'), ('ACTIVE', '')):
            with self.subTest(old=old, new=new): self.assertTrue(status(old, new)['needs_checking'])
        self.assertEqual((status_name('FRIEZED'), status_name('NEW_CODE'), status_name('')), ('Frozen', 'New code', None))

    def test_several_changes_are_newest_first(self):
        self.assertEqual([(a['number'], a['date'], a['change']) for a in alerts(registry())], [(7, DEC, 'status'), (7, NOV, 'end date'), (7, NOV, 'status')])

    def test_other_fields_are_ignored(self):
        self.assertNotIn(9, [a['number'] for a in alerts(registry())])
        for field in ('percent', 'start', 'completed', 'new project'):
            with self.subTest(field): self.assertIsNone(alert('7', [JUNE, NOV, field, '1', '2'], ''))

    def test_running_twice_gives_the_same_result(self):
        r = registry(); before = copy.deepcopy(r)
        self.assertEqual(alerts(r), alerts(r)); self.assertEqual(r, before)


NODE = shutil.which('node')
DRAW = r"""
const [code, cases] = JSON.parse(require('fs').readFileSync(0, 'utf8'));
let draw; const milestone = {show: (name, f) => { if (name === 'alerts') draw = f; }};
const pair = {classList: {remove() {}, toggle() {}}};   // the layout needs a browser, so only the words are tested here
const document = {fonts: {ready: Promise.resolve()}};
class ResizeObserver { observe() {} }
eval(code);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const tools = {esc, num: n => Number(n).toLocaleString('en-US'), day: d => d};
console.log(JSON.stringify(cases.map(([records, project]) => { const box = {querySelector: () => pair}; draw(box, records, project, tools); return box.innerHTML; })));
"""


def draw(cases):
    """What page.js puts on the page for each (records, project)."""
    code = (HERE/'page.js').read_text(encoding='utf-8')
    r = subprocess.run([NODE, '-e', DRAW], input=json.dumps([code, cases]), capture_output=True, text=True, encoding='utf-8')
    if r.returncode: raise AssertionError(r.stderr)
    return json.loads(r.stdout)


def words(page):
    """The words a visitor reads, without the styles, the arrow or the text for screen readers."""
    page = re.sub(r'<style>.*?</style>|<span class="wc-read">.*?</span>', '', page, flags=re.S)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', page))).strip()


def show(records, **project): return words(draw([(records, project)])[0])
STILL = 'DLD still listed the project as under construction on 1 November 2026.'
def move(old, new, dates=(JUNE, NOV), start=''): return alert('7', [*dates, 'due', old, new], start)
def change(old, new, dates=(JUNE, NOV)): return alert('7', [*dates, 'status', old, new], '')


@unittest.skipUnless(NODE, 'needs Node to run page.js')
class Page(unittest.TestCase):
    def test_a_moved_end_date(self):
        self.assertEqual(show([move('2027-05-05', '2027-12-31')]),
                         "Planned end date moved 8 months later Before 5 May 2027 Latest 31 December 2027 240 days later. Seen between DLD's June and November 2026 records.")
        self.assertIn('moved 8 months earlier', show([move('2027-12-31', '2027-05-05')]))

    def test_a_status_change(self):
        self.assertEqual(show([change('NOT_STARTED', 'ACTIVE')]), "Status changed Before Not started Latest Under construction Seen between DLD's June and November 2026 records.")

    def test_a_blank_end_date(self):
        self.assertIn('Planned end date added Before Blank Latest 1 December 2025', show([move('', '2025-12-01')]))
        self.assertIn('Planned end date removed Before 1 December 2025 Latest Blank', show([move('2025-12-01', '')]))

    def test_how_long_a_move_is(self):
        for new, said in (('2026-01-02', '1 day'), ('2026-03-01', '59 days'), ('2026-03-02', '2 months'), ('2027-01-01', '1 year'), ('2027-02-01', '1 year 1 month'), ('2028-12-13', '2 years 11 months')):
            with self.subTest(new=new): self.assertTrue(show([move('2026-01-01', new)]).startswith(f'Planned end date moved {said} later Before'))

    def test_which_change_is_the_main_one(self):
        status, big, small = change('PENDING', 'NOT_STARTED', (NOV, DEC)), move('2027-01-01', '2027-01-31'), move('2027-01-01', '2027-01-30')
        for records, first in (([status, big], 'Planned end date moved 30 days'), ([status, small], 'Status changed'), ([small], 'Planned end date moved 29 days'),
                               ([status, move('', '2027-01-01')], 'Planned end date added'),
                               ([big, move('2027-01-31', '2027-04-30', (NOV, DEC))], 'Planned end date moved 3 months')):
            with self.subTest(first): self.assertTrue(show(records).startswith(first))

    def test_other_changes_are_newest_first(self):
        said = show([change('PENDING', 'NOT_STARTED'), move('2027-05-05', '2027-12-31'), change('NOT_STARTED', 'ACTIVE', (NOV, DEC))])
        self.assertTrue(said.endswith('Other changes Status: Not started → Under construction November to December 2026 Status: Pending → Not started June to November 2026'))
        self.assertNotIn('Other changes', show([move('2027-05-05', '2027-12-31')]))

    def test_latest_is_only_said_of_the_latest_value(self):
        said = show([move('2027-01-01', '2027-06-30'), move('2027-06-30', '2027-07-05', (NOV, DEC))])
        self.assertIn('After 30 June 2027', said); self.assertNotIn('Latest', said)

    def test_two_records_from_one_month_or_two_years(self):
        self.assertIn("DLD's 3 December 2026 and 23 December 2026 records", show([change('PENDING', 'ACTIVE', ('2026-12-03', DEC))]))
        self.assertIn("DLD's December 2026 and January 2027 records", show([change('PENDING', 'ACTIVE', (DEC, '2027-01-08'))]))

    def test_unusual_changes_give_the_reason(self):
        for record, start, why in ((move('2026-01-01', '2027-01-01'), '', 'The date moved by a year or more.'), (move('', '2027-01-01'), '', 'The earlier end date was blank.'),
                                   (move('2027-01-01', ''), '', 'The latest end date is blank.'), (change('ACTIVE', 'FRIEZED'), '', 'This status change is uncommon.'),
                                   (move('2027-01-31', '2027-01-01', start='2027-01-01'), '2027-01-01', 'The end date is not after the start date.')):
            with self.subTest(why):
                said = f'Unusual change. {why} Ask DLD or the developer to confirm.'
                self.assertIn(said, show([record], start=start))
                self.assertIn(said, show([record, move('2027-01-01', '2027-06-30', (NOV, DEC))], start=start))   # also when it is not the main change
        self.assertNotIn('Unusual', show([change('PENDING', 'ACTIVE')]))

    def test_an_end_date_that_has_passed(self):
        for status, due, snap, shown in (('ACTIVE', '2026-10-31', NOV, True), ('ACTIVE', NOV, NOV, False), ('ACTIVE', '2026-11-02', NOV, False), ('ACTIVE', '', NOV, False),
                                         ('ACTIVE', '2020-01-01', None, False), ('FINISHED', '2026-10-31', NOV, False), ('NOT_STARTED', '2026-10-31', NOV, False)):
            with self.subTest(status=status, due=due, snap=snap):
                said = show([change('PENDING', 'ACTIVE')], status=status, due=due, snap=snap)
                self.assertEqual(said.startswith(f'Planned end date has passed Planned end date 31 October 2026 {STILL} Other changes Status: Pending'), shown)
                self.assertEqual('has passed' in said, shown)

    def test_a_moved_end_date_that_has_also_passed_keeps_the_line(self):
        big = move('2026-01-31', '2026-06-30')
        for records, due, line in (([big], '2026-06-30', 'This planned end date has passed.'), ([big, change('PENDING', 'ACTIVE')], '2026-06-30', 'This planned end date has passed.'),
                                   ([big, move('2026-06-30', '2026-07-05', (NOV, DEC))], '2026-07-05', 'The planned end date, 5 July 2026, has passed.')):
            with self.subTest(due=due, n=len(records)):
                said = show(records, status='ACTIVE', due=due, snap=NOV)
                self.assertTrue(said.startswith('Planned end date moved 5 months later')); self.assertIn(f'{line} {STILL}', said)

    def test_the_order_of_the_headlines(self):
        late = dict(status='ACTIVE', due='2026-10-01', snap=NOV)
        big, blank, status, small = move('2026-08-01', '2026-10-01'), move('', '2026-10-01', (NOV, DEC)), change('PENDING', 'ACTIVE', (NOV, DEC)), move('2026-09-20', '2026-10-01')
        for records, project, first in (([small, status, blank, big], late, 'Planned end date moved 2 months'), ([small, status, blank], late, 'Planned end date has passed'),
                                        ([small], late, 'Planned end date has passed'), ([small, status, blank], {}, 'Planned end date added'),
                                        ([small, status], {}, 'Status changed'), ([small], {}, 'Planned end date moved 11 days')):
            with self.subTest(first, n=len(records)): self.assertTrue(show(records, **project).startswith(first))

    def test_text_is_made_safe(self):
        bad = dict(change('PENDING', 'ACTIVE'), old='<img src=x>', new='<b>x')
        for records in ([bad], [bad, move('2027-01-01', '2027-06-30')]):
            page = draw([(records, {})])[0]; self.assertNotIn('<img', page); self.assertNotIn('<b>x', page)


@unittest.skipUnless(NODE, 'needs Node to run page.js')
class RealData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        registry = json.loads((PROJECT/'Data'/'dubai-registry.json').read_text(encoding='utf-8'))
        cls.by = {}
        for a in alerts(registry): cls.by.setdefault(a['number'], []).append(a)
        cls.rows = {r[0]: dict(status=r[4], start=r[6], due=r[7], snap=r[18]) for r in registry['rows']}
        cls.said = dict(zip(cls.by, map(words, draw([(a, cls.rows[n]) for n, a in cls.by.items()]))))

    def test_every_page_reads_properly(self):
        for n, said in self.said.items():
            with self.subTest(n):
                self.assertNotRegex(said, r'(?i)null|undefined|NaN|Invalid|registry|export|handover|late\b|delay|Unusual change\. Ask')
                self.assertEqual(said.count('Unusual change.'), sum(a['needs_checking'] for a in self.by[n]))

    def test_a_passed_end_date_is_shown_only_where_the_record_says_so(self):
        want = {n for n in self.by if (p := self.rows[n])['status'] == 'ACTIVE' and p['due'] and p['due'] < p['snap']}
        self.assertEqual({n for n, said in self.said.items() if 'has passed' in said}, want)
        for n in want:   # the date is always on the page: as the main change, or in the line itself
            d = datetime.date.fromisoformat(self.rows[n]['due']); date = f'{d.day} {d:%B %Y}'
            with self.subTest(n): self.assertRegex(self.said[n], f'Latest {date}|^Planned end date has passed Planned end date {date}|The planned end date, {date}, has passed')

    def test_project_2951(self):
        record, project = alert('2951', [JUNE, NOV, 'due', '', '2025-12-01'], '2024-01-01'), dict(status='ACTIVE', start='2024-01-01', due='2025-12-01', snap=NOV)   # fixed values, so new DLD data does not break this
        self.assertEqual(show([record], **project), f'Planned end date has passed Planned end date 1 December 2025 {STILL} '
                         'Other changes Planned end date added: Blank → 1 December 2025 June to November 2026 Unusual change. The earlier end date was blank. Ask DLD or the developer to confirm.')


if __name__ == '__main__': unittest.main()
