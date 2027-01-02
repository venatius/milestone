"""Write Data/feature-3d.json: planned floors, the outline used and the latest stage of every project with an outline. Standard library only."""
import datetime, json
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
FILE = PROJECT/'Data'/'feature-3d.json'
PART_BUILT = {'cleared ground': 0, 'visually complete': 1}   # any other stage is null: nobody can measure how many floors are up


def read(path): return json.loads(Path(path).read_text(encoding='utf-8'))


def planned_floors(text):
    """DLD stores the count as text. None unless it is a plain whole number above 0."""
    text = str(text)
    return int(text) if text.isascii() and text.isdigit() and int(text) > 0 else None


def latest(stages):
    """{project number: its record with the newest photo date}"""
    out = {}
    for r in stages:
        if r['photo_date'] and (r['number'] not in out or r['photo_date'] > out[r['number']]['photo_date']): out[r['number']] = r
    return out


def records(outlines, stages, floors):
    newest = latest(stages); out = []
    for o in sorted(outlines, key=lambda o: o['number']):
        s = newest.get(o['number'], {}); stage = s.get('stage')
        out.append(dict(number=o['number'], planned_floors=planned_floors(floors.get(o['number'])), outline_used={k: o[k] for k in ('method', 'source', 'source_date')},
                        stage=stage, photo_date=s.get('photo_date'), confidence=s.get('confidence'), estimated_part_built=PART_BUILT.get(stage)))
    return out


def build(data=PROJECT/'Data'):
    floors = {p['number']: p['floors'] for file in sorted(data.glob('community-*.json')) for p in read(file)['projects']}
    return dict(made_on=datetime.date.today().isoformat(), made_by='features/view-3d', projects=records(read(data/'feature-outlines.json')['projects'], read(data/'feature-stages.json')['projects'], floors))


def main():
    out = build(); FILE.write_text(json.dumps(out, ensure_ascii=False, indent=1)+'\n', encoding='utf-8', newline='\n'); rows = out['projects']
    print(f"Saved {len(rows)} projects, {sum(r['planned_floors'] is not None for r in rows)} with planned floors")
    for stage in dict.fromkeys(r['stage'] for r in rows): print(f"  {stage or 'no stage'}: {sum(r['stage'] == stage for r in rows)}")


if __name__ == '__main__': main()
