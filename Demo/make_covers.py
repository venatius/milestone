"""Cut the small pictures of the start page and the lists from the large ones, so a page does not load megabytes for a few tiles.

    pip install Pillow
    python -X utf8 Demo/make_covers.py

Run it after new photos, then build the site again. build_site.py lists the pictures and works without them, only slower.
It writes only new files named ms-cover-*.jpg and never changes an original. A picture that is up to date is skipped.
"""
import os
from PIL import Image
import build_site as site

FOLDER = site.PROJECT/'Images'/'Satellite'
SIZE = {'hero': (1600, 900), 'places': (640, 427), 'stories': (560, 560)}   # pixels. The hero sits behind text
THUMBS = 2400   # width of a sheet of list photos, 12 across
Image.MAX_IMAGE_PIXELS = None   # the originals are our own large sheets


def cut(where, src):
    """The picture itself: the tile or the whole file, cropped around its middle to the shape needed."""
    im = Image.open(FOLDER/src['file']).convert('RGB')
    if where[0] == 'thumbs': return im.resize((THUMBS, round(im.height*THUMBS/im.width)), Image.LANCZOS)
    if src.get('columns'):
        w, h = im.width//src['columns'], im.height//-(-src['count']//src['columns'])
        x, y = src['tile'] % src['columns']*w, src['tile']//src['columns']*h
        im = im.crop((x, y, x+w, y+h))
        if where[0] == 'stories' and w < 200: im = im.crop((w//5, h//5, w-w//5, h-h//5))   # a Sentinel-2 tile is over 1 km wide, so the site itself would be tiny
    width, height = SIZE[where[0]]
    k = min(im.width/width, im.height/height)
    x, y = round((im.width-width*k)/2), round((im.height-height*k)/2)
    return im.crop((x, y, im.width-x, im.height-y)).resize((width, height), Image.LANCZOS)


def make(where, name, src):
    """Write one picture unless it was already made from the same file and tile. After a change of SIZE, delete the ms-cover files first."""
    if not name.startswith('ms-cover-'): raise ValueError(f'{name} could be an original')
    origin, goal = FOLDER/src['file'], FOLDER/name
    note = site.cut_note(src, origin)
    if goal.is_file():
        with Image.open(goal) as old:
            if old.info.get('comment') == note: return False
    part = goal.with_suffix('.part')
    cut(where, src).save(part, 'JPEG', quality=74, optimize=True, progressive=True, comment=note)
    os.replace(part, goal)
    return True


def main():
    data = site.gather()
    for photos, name in (True, 'photos'), (False, 'Sentinel-2 pictures'):
        todo = [c for c in site.cuts(data, photos) if (FOLDER/c[2]['file']).is_file()]   # a shared copy has no Esri photos
        made = sum(make(*c) for c in todo)
        print(f'{name}: {made} made, {len(todo)-made} already up to date')


if __name__ == '__main__': main()
