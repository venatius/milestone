"""Save files whole. A reader never sees half a file, and an update of several files either lands completely or not at all."""
import hashlib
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


class HalfDone(RuntimeError):
    """Some files are new and some are old, because an old one could not be put back."""


def print_of(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def put_back(backup):
    """Undo a replacement that did not finish. A file that somebody changed since then is left alone, and so are the others with it."""
    note = backup/'started.json'
    if not note.exists():
        return
    files = [(Path(goal), backup/old if old else None, was, new) for goal, old, was, new in json.loads(note.read_text(encoding='utf-8'))]
    if any(print_of(goal) not in (was, new) for goal, _, was, new in files):
        note.unlink()
        return
    stuck = []
    for goal, old, was, _ in reversed(files):
        if print_of(goal) == was:
            continue
        try:
            save(goal, old.read_bytes()) if old else goal.unlink(missing_ok=True)
        except OSError:   # another program holds this file. The others still have to go back
            stuck.append(goal.name)
    if stuck:
        raise HalfDone(f"Part of the live site is new and part is old. Close the programs that use {', '.join(stuck)}, then run the update again. "
                       f'The old files are in {backup}.')
    note.unlink()


def replace_all(pairs, backup):
    """Copy every (new file, goal) into place. After any failure, even Ctrl+C, every goal is as it was before.
    After a power cut, the next update puts the old files back first (see only_one)."""
    backup = Path(backup)
    backup.mkdir(parents=True, exist_ok=True)
    parts, files = [], []
    try:
        for i, (new, goal) in enumerate(pairs):   # everything that can fail for a missing file or a full disk happens before the first change
            goal, part, old = Path(goal), beside(Path(goal)), backup/f'{i}-{Path(goal).name}'
            parts.append((part, goal))
            shutil.copy2(new, part)
            if goal.exists():
                shutil.copy2(goal, old)
            files.append([str(goal.resolve()), old.name if old.exists() else None, print_of(old), print_of(part)])
        save(backup/'started.json', files)
        try:
            for part, goal in parts:
                swap(part, goal)
            (backup/'started.json').unlink()
        except BaseException:
            put_back(backup)
            raise
    finally:
        for part, _ in parts:
            part.unlink(missing_ok=True)
    shutil.rmtree(backup, ignore_errors=True)


def only_one(cache):
    """A lock for one update at a time. It ends by itself when the program ends, even after a crash.
    An update that a crash cut off is undone first."""
    Path(cache).mkdir(parents=True, exist_ok=True)
    lock = sqlite3.connect(Path(cache)/'run-lock.db', timeout=0)
    try:
        lock.execute('begin exclusive')
    except sqlite3.OperationalError:
        lock.close()
        raise SystemExit('Another update is already running. Wait until it finishes.')
    try:
        for note in sorted(Path(cache).glob('publish-*/started.json')):
            put_back(note.parent)
    except HalfDone as why:
        lock.close()
        raise SystemExit(str(why))
    return lock
