"""Serve the built site and the private update page on this computer only."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit
from pathlib import Path
import argparse
import gzip
import io
import re
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'Demo'))
import update_server

PAGES = {'demo.html': 'text/html; charset=utf-8', 'demo-dubai.js': 'text/javascript; charset=utf-8'}
PICTURE = r'Images/Satellite/ms-[a-z0-9-]+\.jpg'   # nothing else in the folder can be reached
packed = {}   # path: (file version, compressed page). Made once and again after every build


def compressed(path, version):
    """The page in gzip. Two requests at once may both make it, which is harmless."""
    if packed.get(path, (None,))[0] != version:
        packed[path] = version, gzip.compress(path.read_bytes(), 6)
    return packed[path][1]


def takes_gzip(header):
    """True when Accept-Encoding allows gzip. `gzip;q=0` means it does not."""
    choice = {name.strip().lower(): not re.fullmatch(r'\s*q\s*=\s*0(\.0*)?\s*', q) for name, _, q in (part.partition(';') for part in header.split(','))}
    return choice.get('gzip', choice.get('*', False))


class Handler(SimpleHTTPRequestHandler):
    root = ROOT
    cache = 'no-store'   # the update page and errors. A site file changes this to no-cache: keep it, but ask first

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(self.root), **kwargs)

    def send_head(self):
        self.cache = 'no-store'
        name = unquote(urlsplit(self.path).path).lstrip("/") or "demo.html"
        if update_server.get(self, name):
            return None
        if not update_server.local(self):
            return self.send_error(403)
        if name == 'favicon.ico':   # the icon is inside demo.html, so a browser that asks for a file gets a quiet no
            self.send_response(204)
            return self.end_headers()
        if name in PAGES and (self.root / name).is_file():
            return self.send_page(self.root / name, PAGES[name])
        if not re.fullmatch(PICTURE, name) or not (self.root / name).is_file():
            return self.send_error(404)
        self.cache = 'no-cache'
        self.path = "/" + name
        return super().send_head()

    def send_page(self, path, kind):
        self.cache = 'no-cache'
        info = path.stat()
        version = f'{info.st_mtime_ns:x}-{info.st_size:x}'
        small = takes_gzip(self.headers.get('Accept-Encoding', ''))
        tag = f'"{version}{"-gz" if small else ""}"'   # each form of the page has its own tag
        known = [t.strip().removeprefix('W/') for t in self.headers.get('If-None-Match', '').split(',')]
        same = tag in known or '*' in known
        body = b'' if same else compressed(path, version) if small else path.read_bytes()
        self.send_response(304 if same else 200)
        self.send_header('ETag', tag)
        self.send_header('Vary', 'Accept-Encoding')
        if not same:
            self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(body)))
            if small:
                self.send_header('Content-Encoding', 'gzip')
        self.end_headers()
        return io.BytesIO(body)

    def do_POST(self):
        self.cache = 'no-store'
        update_server.post(self)

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", self.cache)
        super().end_headers()


class Server(ThreadingHTTPServer):
    request_queue_size = 64   # a page asks for many pictures at once


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=4861)
    args = parser.parse_args()
    print(f"Site:        http://127.0.0.1:{args.port}/demo.html\nUpdate data: http://127.0.0.1:{args.port}/update", flush=True)
    Server(("127.0.0.1", args.port), Handler).serve_forever()
