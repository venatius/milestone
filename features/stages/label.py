"""Open the labelling page on this computer. Needs only Python, no extra libraries.

    python -X utf8 features/stages/label.py            the 3 pilot projects
    python -X utf8 features/stages/label.py --unlock   all 30

It starts empty and never shows labels-building.json or labels-test.json.
"""
import argparse, json, re, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import settings as cfg
import sites

PORT = 4862   # keep this fixed: the browser stores the labels under this address


def page_data(name, unlocked, listed, all_sites, shapes):
    """Everything the page gets. No DLD status, progress or dates, no split, and no labels."""
    projects = []
    for p in listed:
        if not (unlocked or p['pilot']): continue
        s, shape = all_sites[p['number']], shapes.get(p['number'])
        projects.append(dict(number=p['number'], name=s['name'], area=s['area'], outline=shape['shape'] if shape else None, radius=s['radius'],
                             photos=[dict(x, centre=sites.centre(x['url'])) for x in p['photos']]))
    return dict(name=name, unlocked=unlocked, stages=cfg.STAGES, question=cfg.WORK_QUESTION, answers=cfg.WORK_ANSWERS, definitions=cfg.DEFINITIONS, projects=projects)


def page(data):
    html = (sites.HERE/'label.html').read_text(encoding='utf-8')
    if html.count('@@DATA@@') != 1: raise SystemExit('label.html needs exactly one @@DATA@@')
    return html.replace('@@DATA@@', json.dumps(data, ensure_ascii=False).replace('<', '\\u003c')).encode('utf-8')


def file_name(text):
    if not re.fullmatch(r'[a-z0-9-]{1,30}', text) or text in ('building', 'test'): raise argparse.ArgumentTypeError('use small letters, numbers and -, but not "building" or "test"')
    return text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--name', default='new', type=file_name, help='saves labels-<name>.json, and keeps its answers apart from other names'); ap.add_argument('--unlock', action='store_true', help='show all 30 projects after the pilot')
    ap.add_argument('--no-browser', action='store_true', help='print the address without opening it'); args = ap.parse_args()
    body = page(page_data(args.name, args.unlock, sites.read(sites.PROJECT_LIST)['projects'], sites.load(), sites.outlines()))

    class Page(BaseHTTPRequestHandler):
        def do_GET(self):
            found = self.path == '/'
            self.send_response(200 if found else 404); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.send_header('Cache-Control', 'no-store'); self.end_headers()
            if found: self.wfile.write(body)

        def log_message(self, *args): pass

    class Server(ThreadingHTTPServer): allow_reuse_address = False   # on Windows, reuse would let two copies share the port

    try: server = Server(('127.0.0.1', PORT), Page)
    except OSError: raise SystemExit(f'Port {PORT} is busy. Close the other labelling window first.')
    address = f'http://127.0.0.1:{PORT}/'
    print(f'Labelling page: {address}\nKeep this window open. Press Ctrl+C to stop. Your labels stay in the browser.', flush=True)
    if not args.no_browser: webbrowser.open(address)
    try: server.serve_forever()
    except KeyboardInterrupt: pass


if __name__ == '__main__': main()
