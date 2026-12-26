"""Example feature: how long each project was planned to take, from the DLD start and end dates. Copy this folder to start yours."""
import datetime, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
# The columns of each row in Data/dubai-registry.json. place, area, developer and escrow are positions in the lists of the same name.
COLUMNS = 'number name arabic kind status percent start due completed units villas place area developer escrow floors parcel description seen'.split()


def projects():
    rows = json.loads((PROJECT/'Data'/'dubai-registry.json').read_text(encoding='utf-8'))['rows']
    return [dict(zip(COLUMNS, r)) for r in rows]


def planned_days(p):
    """Days from the DLD start date to the DLD end date, or None when a date is missing or the dates are the wrong way round."""
    if not p['start'] or not p['due']: return None
    days = (datetime.date.fromisoformat(p['due'])-datetime.date.fromisoformat(p['start'])).days
    return days if days > 0 else None


def main():
    chosen = [p for p in projects() if p['status'] == 'ACTIVE'][:5]   # five projects are enough to share a first example
    out = dict(made_on=datetime.date.today().isoformat(), made_by='features/example',
               projects=[dict(number=p['number'], start=p['start'] or None, due=p['due'] or None, planned_days=planned_days(p)) for p in chosen])
    file = HERE/'feature-example.json'   # yours goes in PROJECT/'Data'/'feature-<name>.json'
    file.write_text(json.dumps(out, indent=1), encoding='utf-8')
    print('Saved', file.name, 'with projects', ', '.join(str(p['number']) for p in chosen))


if __name__ == '__main__': main()
