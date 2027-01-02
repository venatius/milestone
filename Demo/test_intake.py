"""Checks on reading DLD files: bad files stop, broken rows never replace good data, and only real changes are logged.

    python -X utf8 Demo/test_intake.py
Works in a temporary folder and needs no database.
"""
import csv
import tempfile
import unittest
from pathlib import Path


HEAD = ['project_number', 'project_id', 'project_name', 'project_status', 'percent_completed', 'project_start_date', 'project_end_date',
        'completion_date', 'master_project_en', 'area_name_en', 'no_of_units', 'no_of_villas', 'load_timestamp']
from pipeline import common, intake


def rows(n=100, day='2026-01-01', **change):
    base = [dict(zip(HEAD, [i, 900+i, f'P{i}', 'ACTIVE', '40', '2025-01-01', '2027-01-01', '', 'Testville', 'Area', 10, 0, day+' 10:00:00'])) for i in range(1, n+1)]
    base[0].update(change)
    return base


class Intake(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.dir = Path(self.box.name)
        self.db = intake.database(self.dir/'t.db')

    def tearDown(self):
        self.db.close()
        self.box.cleanup()

    def load(self, data, head=HEAD, name='projects_test.csv'):
        path = self.dir/name
        with open(path, 'w', encoding='utf-8', newline='') as h:
            w = csv.DictWriter(h, head, extrasaction='ignore')
            w.writeheader()
            w.writerows(data)
        return intake.intake(common.Run(), self.db, path)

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
        with self.assertRaises(common.Stop):
            self.load(rows(), [h for h in HEAD if h != 'project_end_date'])

    def test_half_a_file_stops(self):
        self.load(rows())
        with self.assertRaises(common.Stop):
            self.load(rows(50, '2026-01-08'))
        self.assertEqual(self.db.execute('select count(*) from snapshots').fetchone()[0], 1)

    def test_repeated_project_stops(self):
        with self.assertRaises(common.Stop):
            self.load(rows(project_number=2))

    def test_impossible_progress_stops(self):
        with self.assertRaises(common.Stop):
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
        with self.assertRaises(common.Stop):
            self.load(page[:50], head, 'projects-2026-03-01.csv')

    # ------------------------------------------------------------ broken rows and dates

    def page(self, *lines, day='2026-02-01', n=100):
        """The web page's file as raw text: projects 1 to n, and then any extra lines."""
        text = [','.join(f'"{c}"' for c in PAGE)]
        text += [page_row(i) for i in range(1, n+1) if not any(str(line).startswith(f'"{i}",') for line in lines)]
        path = self.dir/f'projects-{day}.csv'
        path.write_text('\n'.join([*text, *lines])+'\n', encoding='utf-8')
        run = common.Run()
        intake.intake(run, self.db, path)
        return {c[1]: (c[2], c[3]) for c in run.checks}

    def record(self, number, taken='2026-02-01'):
        return dict(self.db.execute('select * from projects where number=? and taken=?', (number, taken)).fetchone())

    def test_commas_after_an_unescaped_quote_are_mended_from_both_ends(self):
        self.load(rows(project_description_en='The "Seven" tower, Dubai', no_of_units=119), HEAD+['project_description_en'])
        got = self.page(page_row(1, text='The "Seven" tower, by A, Dubai', units=119))
        r = self.record(1)
        self.assertEqual((r['area'], r['master'], r['units'], r['due'], r['description'], r['seen']), ('Area', 'Testville', 119, '2027-01-01', 'The "Seven" tower, Dubai', '2026-02-01'))
        self.assertEqual(got['Every row has its columns in place'][0], 'warning')
        self.assertIn('[1]', got['Every row has its columns in place'][1])

    def test_a_row_broken_over_two_lines_is_mended(self):
        self.load(rows())
        self.page(page_row(1, text='"Tower A & \nTower B"', units=1080))
        self.assertEqual((self.record(1)['units'], self.record(1)['area']), (1080, 'Area'))

    def test_a_row_that_cannot_be_read_with_certainty_keeps_the_last_record(self):
        self.load(rows(no_of_units=119))
        for day, line in (('2026-02-01', page_row(1, text='A "b", c', area='Never seen', units=5)),   # an area nobody knows
                          ('2026-02-02', '"1","P1","ACTIVE"'),                                          # half a row
                          ('2026-02-03', page_row(1, units='Dubai'))):                                  # words where a number belongs
            got = self.page(line, day=day)
            r = self.record(1, day)
            self.assertEqual((r['units'], r['area'], r['seen']), (119, 'Area', '2026-01-01'), line)
            self.assertEqual(got['Every row can be read'], ('warning', '1 broken rows were left out: [1]. 1 of them keep their last good record'))

    def test_a_broken_row_in_the_full_export_keeps_the_last_record(self):
        self.load(rows())
        self.load(rows(day='2026-01-08', no_of_units='Dubai'))
        self.assertEqual((self.record(1, '2026-01-08')['units'], self.record(1, '2026-01-08')['seen']), (10, '2026-01-01'))
        self.assertEqual(self.db.execute('select count(*) from changes').fetchone()[0], 0)

    def test_many_broken_rows_stop(self):
        with self.assertRaises(common.Stop):
            self.page(*[page_row(i, units='Dubai') for i in range(1, 6)])

    def test_an_area_never_seen_before_is_reported(self):
        self.load(rows())
        got = self.page(page_row(1, area='New Island'))
        self.assertEqual(got['Every area and community is a known one'], ('warning', 'New Island (1)'))

    def test_impossible_dates_stop(self):
        for change in ({'project_end_date': '2026-13-45'}, {'project_end_date': '01/12/2027'}, {'day': '01/12/2026'}, {'day': '2099-01-01'}, {'day': '2026-02-30'}):
            with self.assertRaises(common.Stop, msg=change):
                self.load(rows(**change))
        with self.assertRaises(common.Stop) as why:   # the web page's file has no date inside
            self.load([dict(zip(PAGE, [1]))], PAGE, 'download.csv')
        self.assertIn('Put the day', str(why.exception))

    def test_nan_is_read_as_blank(self):
        self.load(rows(no_of_units='nan', no_of_villas='nan', percent_completed='NaN'))
        self.assertEqual([self.record(1, '2026-01-01')[k] for k in ('units', 'villas', 'percent')], [0, 0, None])

    def test_more_than_two_in_a_hundred_missing_projects_stop(self):
        self.load(rows())
        self.load(rows(99, '2026-01-08'))
        with self.assertRaises(common.Stop):
            self.load(rows(96, '2026-01-09'))

    def test_a_failure_while_comparing_saves_nothing(self):
        self.load(rows())
        was, intake.compare = intake.compare, lambda *a: 1/0
        try:
            with self.assertRaises(ZeroDivisionError):
                self.load(rows(day='2026-01-08'))
        finally:
            intake.compare = was
        self.assertEqual(self.db.execute('select (select count(*) from snapshots), (select count(*) from projects)').fetchone()[:], (1, 100))

    # ------------------------------------------------------------ status

    def test_the_status_is_the_one_in_the_file(self):
        self.load(rows(project_status='NOT_STARTED', percent_completed='1'))
        self.page(page_row(1, percent=''), page_row(2, percent='0'))
        self.assertEqual({r[0] for r in self.db.execute("select status from projects where taken='2026-02-01'")}, {'ACTIVE'})

    def statuses(self):
        return [tuple(r) for r in self.db.execute("select previous, taken, old, new from changes where field='status' order by taken")]

    def test_only_a_real_status_change_is_logged(self):
        self.load(rows(project_status='PENDING'))
        self.page()
        self.assertEqual(self.statuses(), [('2026-01-01', '2026-02-01', 'PENDING', 'ACTIVE')])

    def test_not_started_to_active_waits_for_a_full_export(self):
        self.load(rows(project_status='NOT_STARTED', percent_completed='0'))
        self.page(page_row(1, percent='3'))
        self.assertEqual(self.statuses(), [])
        self.load(rows(day='2026-03-01', project_status='NOT_STARTED'))
        self.assertEqual(self.statuses(), [])
        self.page(day='2026-04-01')
        self.load(rows(day='2026-05-01', project_status='ACTIVE'))
        self.assertEqual(self.statuses(), [('2026-03-01', '2026-05-01', 'NOT_STARTED', 'ACTIVE')])


PAGE = ['PROJECT_NUMBER', 'PROJECT_EN', 'PROJECT_STATUS', 'PERCENT_COMPLETED', 'START_DATE', 'END_DATE', 'COMPLETION_DATE', 'DESCRIPTION_EN', 'AREA_EN', 'CNT_LAND', 'CNT_BUILDING', 'CNT_VILLA', 'CNT_UNIT', 'MASTER_PROJECT_EN']


def page_row(i, text='Homes', area='Area', units=10, percent='40'):
    """One line exactly as DLD writes it: every value in quotes, and quotes inside the text not escaped."""
    return ','.join(f'"{v}"' for v in (i, f'P{i}', 'ACTIVE', percent, '2025-01-01 00:00:00', '2027-01-01 00:00:00', '', text, area, 0, 1, 0, units, ''))


if __name__ == '__main__':
    unittest.main(verbosity=1, buffer=True)
