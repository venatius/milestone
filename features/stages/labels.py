"""Check one label file: python -X utf8 features/stages/labels.py labels-rayyan.json"""
import sys
from collections import Counter
from pathlib import Path

import settings as cfg
import sites

BARE = 'cleared ground'
FIELDS = {'number', 'photo_date', 'release', 'stage', 'sign_of_work'}


def key(row): return row['number'], row['photo_date'], row['release']


def expected(listed): return {(p['number'], x['photo_date'], x['release']): p for p in listed for x in p['photos']}


def problems(file, listed, name=None):
    """What is wrong with a label file, in plain words. An empty list means every label in it is valid."""
    if not isinstance(file, dict) or not isinstance(file.get('labels'), list): return ['This is not a label file']
    out, known, seen = [], expected(listed), Counter()
    if name and file.get('name') != name: out.append(f"The file says it belongs to {file.get('name')!r}, not {name!r}")
    if file.get('definitions') != cfg.DEFINITIONS: out.append('The stage definitions changed after these labels were made. Label the photos again')
    for i, r in enumerate(file['labels'], 1):
        if not isinstance(r, dict) or set(r) != FIELDS: out.append(f'Label {i} does not have exactly these fields: {", ".join(sorted(FIELDS))}'); continue
        where = f"Project {r['number']}, photo {r['photo_date']}"
        if key(r) not in known: out.append(f'{where}: not in projects.json'); continue
        seen[key(r)] += 1
        if seen[key(r)] == 2: out.append(f'{where}: labelled twice')
        if r['stage'] not in cfg.STAGES: out.append(f"{where}: {r['stage']!r} is not a stage")
        # An agreed file may hold null here, when two people gave different answers to this side question.
        allowed = cfg.WORK_ANSWERS+([None] if file.get('name') == 'agreed' else []) if r['stage'] == BARE else [None]
        if r['sign_of_work'] not in allowed: out.append(f"{where}: {r['sign_of_work']!r} does not fit \"{cfg.WORK_QUESTION}\"")
    return out


def load(path, listed, name=None):
    """{photo key: label}, or stop with every problem listed."""
    if not Path(path).is_file(): raise SystemExit(f'{path} does not exist')
    try: file = sites.read(path)
    except ValueError as e: raise SystemExit(f'{path} is not valid JSON ({e})')
    wrong = problems(file, listed, name)
    if wrong: raise SystemExit(f'{path} has {len(wrong)} problems:\n'+'\n'.join('  '+w for w in wrong))
    return {key(r): r for r in file['labels']}


def main():
    if len(sys.argv) != 2: raise SystemExit(__doc__)
    path, listed = Path(sys.argv[1]), sites.read(sites.PROJECT_LIST)['projects']
    got, want = load(path, listed, next((n for n in cfg.LABELLERS if path.name.startswith(f'labels-{n}')), None)), expected(listed)
    pilot = [k for k, p in want.items() if p['pilot']]
    print(f'Every label is valid. {len(got)} of {len(want)} photos are labelled, and {sum(k in got for k in pilot)} of the {len(pilot)} pilot photos.')
    for p in listed:
        left = [k[1] or 'unknown date' for k in want if k[0] == p['number'] and k not in got]
        if 0 < len(left) < len(p['photos']): print(f"  Project {p['number']} is missing {', '.join(left)}")


if __name__ == '__main__': main()
