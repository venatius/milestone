"""The parts every step shares: where files live, the list of checks, and how numbers and dates are read."""
import datetime as dt
import json
import math
import re
import sys
from pathlib import Path

DEMO = Path(__file__).resolve().parent.parent
PROJECT = DEMO.parent
DATA = PROJECT/'Data'
SAT = PROJECT/'Images'/'Satellite'
DB = DATA/'milestone.db'
REVIEW = DATA/'position-review.csv'
CONFIG = DATA/'pipeline-communities.json'


class Stop(Exception):
    """A check failed. Nothing is published."""


class Run:
    """Collects every check so the run can be explained afterwards."""
    def __init__(self, started=None, area=''):
        self.started = started or dt.datetime.now()
        self.area = area   # set when this area runs next to others, so its lines can be told apart
        self.checks = []
        self.clock = []    # [step, first second, last second]
        self.taken, self.held = '', 0   # the DLD date and the positions that wait for a person, for the report

    def say(self, text):
        sys.stdout.write(''.join(f"{self.area+' | ' if self.area else ''}{line}\n" for line in text.split('\n')))
        sys.stdout.flush()

    def check(self, step, name, ok, detail='', stop=True):
        self.checks.append((f'{step}, {self.area}' if self.area else step, name, 'pass' if ok else ('stop' if stop else 'warning'),
                            str(detail)))
        self.say(f"   {'PASS' if ok else ('STOP' if stop else 'WARN')}  {name}{': ' + str(detail) if detail != '' else ''}")
        if not ok and stop:
            raise Stop(f'{step}: {name}. {detail}')

    def step(self, text):
        self.close()
        self.clock.append([text, self.now(), None])
        self.say(f'{text}   [{self.now()} s]')

    def now(self):
        return int((dt.datetime.now()-self.started).total_seconds())

    def close(self):
        if self.clock and self.clock[-1][2] is None:
            self.clock[-1][2] = self.now()


def num(v):
    """A normal number, or None. The words nan and inf are blanks in some exports."""
    try:
        value = float(v)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def real_date(text):
    """True for a day that exists, written as 2026-12-28."""
    try:
        return bool(re.fullmatch(r'(19|20|21)\d\d-\d\d-\d\d', text)) and bool(dt.date.fromisoformat(text))
    except ValueError:
        return False


def compact(data):
    return json.dumps(data, ensure_ascii=False, separators=(',', ':'))
