"""Save files whole. A reader never sees half a file, and an update of several files either lands completely or not at all."""
import json
import os
import shutil
import sqlite3
import threading
import time
from pathlib import Path


def swap(part, goal):
    """Put a finished file in place. Windows refuses for a moment while another program reads the old one."""
    for turn in range(6):
        try:
            return os.replace(part, goal)
        except PermissionError:
            if turn == 5:
                raise
            time.sleep(.2)


def beside(path):
    return path.with_name(f'{path.name}.{os.getpid()}-{threading.get_ident()}.part')


def save(path, content):
    """Text, bytes, or anything else as JSON."""
    path, part = Path(path), beside(Path(path))
    if not isinstance(content, (str, bytes)):
        content = json.dumps(content)
    try:
        part.write_bytes(content.encode('utf-8') if isinstance(content, str) else content)
        swap(part, path)
    finally:
        part.unlink(missing_ok=True)


def replace_all(pairs, backup):
    """Copy every (new file, goal) into place. After any failure, even Ctrl+C, every goal is as it was before."""
    backup = Path(backup)
    backup.mkdir(parents=True, exist_ok=True)
    ready, done = [], []
    try:
        for i, (new, goal) in enumerate(pairs):   # everything that can fail for a missing file or a full disk happens before the first change
            goal, part, old = Path(goal), beside(Path(goal)), backup/f'{i}-{Path(goal).name}'
            ready.append(part)
            shutil.copy2(new, part)
            if goal.exists():
                shutil.copy2(goal, old)
            done.append((part, goal, old if goal.exists() else None))
        changed = []
        try:
            for part, goal, old in done:
                changed.append((goal, old))
                swap(part, goal)
        except BaseException:
            for goal, old in reversed(changed):
                if old:
                    again = beside(goal)
                    shutil.copy2(old, again)
                    swap(again, goal)
                else:
                    goal.unlink(missing_ok=True)
            raise
    finally:
        for part in ready:
            part.unlink(missing_ok=True)
    shutil.rmtree(backup, ignore_errors=True)


def only_one(cache):
    """A lock for one update at a time. It ends by itself when the program ends, even after a crash."""
    Path(cache).mkdir(parents=True, exist_ok=True)
    lock = sqlite3.connect(Path(cache)/'run-lock.db', timeout=0)
    try:
        lock.execute('begin exclusive')
    except sqlite3.OperationalError:
        lock.close()
        raise SystemExit('Another update is already running. Wait until it finishes.')
    return lock
