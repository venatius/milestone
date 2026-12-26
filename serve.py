"""Serve only Milestone demo deliverables on loopback."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, unquote, urlsplit
from pathlib import Path
import argparse
import re
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'Demo'))
import update_server
ROUTES = {
    'Data/google-earth-history-provenance.json': 'Data/google-earth-history-provenance.json',
    'Data/radar-exploratory-2026-10-28.json': 'Data/radar-exploratory-2026-10-28.json',
    'Data/radar-orchid-control-candidate-2026-10-28.json': 'Data/radar-orchid-control-candidate-2026-10-28.json',
    'Data/radar-verdes-candidate-2026-10-28.json': 'Data/radar-verdes-candidate-2026-10-28.json',
    'Data/registry-evidence.json': 'Data/registry-evidence.json',
    'Demo/earthengine-demo.js': 'Demo/earthengine-demo.js',
    'Demo/earthengine-exploratory.js': 'Demo/earthengine-exploratory.js',
    'Demo/earthengine-orchid-control-candidate.js': 'Demo/earthengine-orchid-control-candidate.js',
    'Demo/earthengine-verdes-candidate.js': 'Demo/earthengine-verdes-candidate.js',
    'Images/Satellite/community-context-2018.png': 'Images/Satellite/community-context-2018.png',
    'Images/Satellite/community-context-2022.png': 'Images/Satellite/community-context-2022.png',
    'Images/Satellite/community-context-2026.png': 'Images/Satellite/community-context-2026.png',
    'Images/Satellite/google-earth-after-2026-06-07.png': 'Images/Satellite/google-earth-after-2026-06-07.png',
    'Images/Satellite/google-earth-before-2022-02-25.png': 'Images/Satellite/google-earth-before-2022-02-25.png',
    'Images/Satellite/optical-2018.png': 'Images/Satellite/optical-2018.png',
    'Images/Satellite/optical-2022.png': 'Images/Satellite/optical-2022.png',
    'Images/Satellite/optical-2026.png': 'Images/Satellite/optical-2026.png',
    'Images/Satellite/orchid-candidate-2026.png': 'Images/Satellite/orchid-candidate-2026.png',
    'Images/Satellite/verdes-candidate-2026.png': 'Images/Satellite/verdes-candidate-2026.png',
    'Images/Screenshots/demo-preview.png': 'Images/Screenshots/demo-preview.png',
    'community-context-2018.png': 'Images/Satellite/community-context-2018.png',
    'community-context-2022.png': 'Images/Satellite/community-context-2022.png',
    'community-context-2026.png': 'Images/Satellite/community-context-2026.png',
    'demo-preview.png': 'Images/Screenshots/demo-preview.png',
    'demo.html': 'demo.html',
    'demo-dubai.js': 'demo-dubai.js',
    'earthengine-demo.js': 'Demo/earthengine-demo.js',
    'earthengine-exploratory.js': 'Demo/earthengine-exploratory.js',
    'earthengine-orchid-control-candidate.js': 'Demo/earthengine-orchid-control-candidate.js',
    'earthengine-verdes-candidate.js': 'Demo/earthengine-verdes-candidate.js',
    'google-earth-after-2026-06-07.png': 'Images/Satellite/google-earth-after-2026-06-07.png',
    'google-earth-before-2022-02-25.png': 'Images/Satellite/google-earth-before-2022-02-25.png',
    'google-earth-history-provenance.json': 'Data/google-earth-history-provenance.json',
    'optical-2018.png': 'Images/Satellite/optical-2018.png',
    'optical-2022.png': 'Images/Satellite/optical-2022.png',
    'optical-2026.png': 'Images/Satellite/optical-2026.png',
    'orchid-candidate-2026.png': 'Images/Satellite/orchid-candidate-2026.png',
    'radar-exploratory-2026-10-28.json': 'Data/radar-exploratory-2026-10-28.json',
    'radar-orchid-control-candidate-2026-10-28.json': 'Data/radar-orchid-control-candidate-2026-10-28.json',
    'radar-verdes-candidate-2026-10-28.json': 'Data/radar-verdes-candidate-2026-10-28.json',
    'registry-evidence.json': 'Data/registry-evidence.json',
    'verdes-candidate-2026.png': 'Images/Satellite/verdes-candidate-2026.png',
    'weekly-report-2026-10-28.html': 'weekly-report-2026-10-28.html',
}
REPORT_FOLDERS = ("Documents/PDF/Weekly Reports", "Archive/Weekly Reports")


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def send_head(self):
        name = unquote(urlsplit(self.path).path).lstrip("/") or "demo.html"
        if update_server.get(self, name):
            return None
        target = ROUTES.get(name)
        basename = name.rsplit("/", 1)[-1]
        if target is None and re.fullmatch(r"Images/Satellite/ms-[a-z0-9-]+\.jpg", name) and (ROOT / name).is_file():
            target = name
        if target is None and basename.startswith("Milestone_Weekly_Progress_") and basename.endswith(".pdf") and "\\" not in basename:
            for folder in REPORT_FOLDERS:
                candidate = f"{folder}/{basename}"
                if name in (basename, candidate) and (ROOT / candidate).is_file():
                    target = candidate
                    break
        if target is None:
            self.send_error(404)
            return None
        self.path = "/" + quote(target)
        return super().send_head()

    def do_POST(self):
        update_server.post(self)

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=4861)
    args = parser.parse_args()
    print(f"Site:        http://127.0.0.1:{args.port}/demo.html\nUpdate data: http://127.0.0.1:{args.port}/update", flush=True)
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
