"""Save one overview photo of Dubai for the map page, so the map still works without internet.

Source: Esri World Imagery Wayback, the same release as the live map. Local research use only.
Writes Images/Satellite/ms-map-dubai.jpg and Data/dubai-map.json. Run it again only for a newer release."""
import io, json, math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests
from PIL import Image

PROJECT = Path(__file__).resolve().parent.parent
RELEASE, DATE, ZOOM = 12718, '2026-12-17', 12
WEST, SOUTH, EAST, NORTH = 54.85, 24.78, 55.62, 25.40
URL = 'https://wayback.maptiles.arcgis.com/arcgis/rest/services/World_Imagery/WMTS/1.0.0/default028mm/MapServer/tile/{}/{}/{}/{}'


def main():
    n = 2**ZOOM
    col = lambda lon: int((lon+180)/360*n)
    row = lambda lat: int((1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n)
    lon = lambda x: x/n*360-180
    lat = lambda y: math.degrees(math.atan(math.sinh(math.pi*(1-2*y/n))))
    x0, x1, y0, y1 = col(WEST), col(EAST)+1, row(NORTH), row(SOUTH)+1
    cells = [(x, y) for x in range(x0, x1) for y in range(y0, y1)]

    def tile(c):
        for turn in range(4):
            try:
                r = requests.get(URL.format(RELEASE, ZOOM, c[1], c[0]), timeout=20)
                if r.ok: return Image.open(io.BytesIO(r.content)).convert('RGB')
            except requests.RequestException: pass
        raise SystemExit(f'Esri did not return tile {c}. Nothing was saved.')
    with ThreadPoolExecutor(8) as pool: tiles = list(pool.map(tile, cells))
    out = Image.new('RGB', ((x1-x0)*256, (y1-y0)*256))
    for (x, y), t in zip(cells, tiles): out.paste(t, ((x-x0)*256, (y-y0)*256))
    out.save(PROJECT/'Images'/'Satellite'/'ms-map-dubai.jpg', quality=82, optimize=True)
    info = dict(file='ms-map-dubai.jpg', width=out.width, height=out.height, bbox=[round(v, 6) for v in (lon(x0), lat(y1), lon(x1), lat(y0))], release=DATE, releaseId=RELEASE)
    (PROJECT/'Data'/'dubai-map.json').write_text(json.dumps(info, indent=1), encoding='utf-8')
    print(info, len(cells), 'tiles')


if __name__ == '__main__': main()
