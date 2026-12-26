"""Save named places for Dubai from Overture Maps (open data) into the pipeline cache.

    python -X utf8 Demo/fetch_overture.py
Needs: python -m pip install duckdb. Refreshed about once a month by run_pipeline.py.
Licence: CDLA Permissive 2.0 or Apache 2.0, depending on the source of each place. Credit Overture Maps Foundation.
"""
import re
import time
from pathlib import Path

import duckdb

DUBAI = (54.88, 24.75, 55.60, 25.36)
S3 = 's3://overturemaps-us-west-2/release/'
WANT = {'places': ('places/type=place', """names.primary as "name", to_json(names.common) as other, (bbox.xmin+bbox.xmax)/2 as lon, (bbox.ymin+bbox.ymax)/2 as lat, confidence, to_json(sources) as sources""")}


def save(kind, cache, box=DUBAI):
    folder, columns = WANT[kind]
    db = duckdb.connect()
    db.execute("install httpfs; load httpfs; set s3_region='us-west-2'; set enable_progress_bar=false")
    files = [r[0] for r in db.execute(f"select file from glob('{S3}20*/theme={folder}/*')").fetchall()]
    release = max(re.search(r'release/([^/]+)/', f)[1] for f in files)
    w, s, e, n = box
    out = Path(cache)/f'overture-{kind}.parquet'
    part = out.with_suffix('.part')
    db.execute(f"copy (select id, {columns} from read_parquet('{S3}{release}/theme={folder}/*') where bbox.xmin between {w} and {e} and bbox.ymin between {s} and {n}) to '{part.as_posix()}' (format parquet)")
    part.replace(out)
    return release, db.execute(f"select count(*), count(\"name\") from '{out.as_posix()}'").fetchone()


if __name__ == '__main__':
    start = time.time()
    cache = Path.home()/'.milestone-cache'
    print(*save('places', cache), round(time.time()-start), 's', flush=True)
