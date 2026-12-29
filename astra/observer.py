"""Opt-in, read-only tail of local Codex rollouts for one selected working directory."""

import json
import os
import re
from datetime import date, timedelta
from pathlib import Path
from time import time

from .work import Status, Turn

# Session instructions can be very long. The cwd precedes them in session_meta.
META = re.compile(rb'"type"\s*:\s*"session_meta"\s*,\s*"payload"\s*:\s*\{')
CWD = re.compile(rb'"cwd"\s*:\s*("(?:[^"\\]|\\.)*")')
MAX_READ = 1024 * 1024
MAX_RECORD = 256 * 1024


def project_key(value):
    # Canonical Windows paths from Codex sometimes carry the extended-length prefix.
    return os.path.normcase(os.path.normpath(str(value).removeprefix("\\\\?\\")))


def matches(file, project):
    header = file.readline(8192)
    if not META.search(header[:256]):
        return False
    match = CWD.search(header)
    if not match:
        return False
    try:
        return project_key(json.loads(match[1])) == project
    except ValueError:
        return False


class Tail:
    def __init__(self):
        self.turn = Turn()
        self.offset = 0
        self.modified = 0

    def read(self, path, stat, project, since):
        if self.modified == stat.st_mtime_ns and self.offset == stat.st_size:
            return
        with path.open("rb") as file:
            if not matches(file, project):
                self.turn = Turn()
                self.offset = stat.st_size
                self.modified = stat.st_mtime_ns
                return
            if stat.st_size < self.offset or stat.st_size - self.offset > MAX_READ:
                # A replaced file or a large burst must not inherit outstanding calls.
                self.turn = Turn()
                self.offset = max(0, stat.st_size - MAX_READ)
            file.seek(self.offset)
            while file.tell() < stat.st_size:
                line = file.readline(min(MAX_RECORD, stat.st_size - file.tell()))
                if line.endswith(b"\n"):
                    self.turn.consume(line, since)
                elif len(line) < MAX_RECORD:
                    break  # Writer has not finished this record. Retry next poll.
                self.offset = file.tell()
            self.modified = stat.st_mtime_ns


class ProjectFeed:
    def __init__(self, project: Path, sessions=None, since=None):
        self.project = project_key(project)
        if sessions is None:
            home = os.environ.get("CODEX_HOME") or Path.home() / ".codex"
            sessions = Path(home) / "sessions"
        self.sessions = sessions
        self.since = time() if since is None else since
        self.tails = {}

    def candidates(self):
        # Don't walk the full history. A resumed rollout lives under its original date.
        today = date.today()
        for days in range(7):
            day = today - timedelta(days=days)
            folder = self.sessions / day.strftime("%Y/%m/%d")
            try:
                with os.scandir(folder) as entries:
                    for entry in entries:
                        if not (entry.name.startswith("rollout-") and entry.name.endswith(".jsonl")):
                            continue
                        if not entry.is_file(follow_symlinks=False):
                            continue
                        stat = entry.stat(follow_symlinks=False)
                        if stat.st_mtime >= self.since - 1:
                            yield stat.st_mtime_ns, Path(entry.path), stat
            except FileNotFoundError:
                continue

    def poll(self):
        try:
            if not self.sessions.is_dir():
                self.tails.clear()
                return Status("missing")
            recent = sorted(self.candidates(), reverse=True)[:12]
        except OSError:
            return Status("unavailable")
        active = {}
        issue = False
        for _, path, stat in recent:
            tail = self.tails.get(path) or Tail()
            try:
                tail.read(path, stat, self.project, self.since)
            except OSError:
                issue = True
            active[path] = tail
        self.tails = active
        latest = max(
            (tail.turn.status for tail in active.values()), key=lambda s: s.at, default=Status()
        )
        if issue and not latest.at:
            return Status("unavailable")
        if latest.task == "working" and time() - latest.at > 1800:
            return Status("quiet", latest.test if latest.test != "running" else "", latest.at)
        return latest
