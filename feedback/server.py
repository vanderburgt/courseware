#!/usr/bin/env python3
"""Feedback service for the course pages. Standard library only (Python 3.11+).

Runs in the course-site container next to nginx (deploy/50-feedback.sh starts it) and
listens on 127.0.0.1 only. nginx serves it under /feedback/ behind the site key, so only
participants with the key reach it.

  POST   /feedback/api/items            a participant's feedback (JSON); the same id again updates it
  GET    /feedback/api/items[?page=/p/] all feedback, or one page's (instructor)
  GET    /feedback/api/items.csv        the same as CSV (instructor)
  PATCH  /feedback/api/items/<id>       {"done": true|false} (instructor)
  DELETE /feedback/api/items/<id>       (instructor)
  POST   /feedback/api/login            {"key": "..."}: sets the instructor cookie
  POST   /feedback/api/logout
  GET    /feedback/                     the instructor's list page (docent.html)
  GET    /feedback/api/health

Instructor = the cookie set by logging in with DOCENT_KEY (a Coolify environment
variable, 12 characters or more). Without DOCENT_KEY nobody can read the feedback.

Data: one SQLite file in FEEDBACK_DIR (default /data/feedback). Mount a persistent
volume at /data, or the feedback is gone after a redeploy; the list page warns when
the directory is not on a mounted volume. No IP addresses are stored; they are only
kept in memory for the rate limit.
"""
import csv
import hashlib
import hmac
import io
import json
import os
import re
import sqlite3
import sys
import threading
import time
import traceback
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote_plus

HERE = Path(__file__).resolve().parent
DIR = Path(os.environ.get("FEEDBACK_DIR", "/data/feedback"))
DB = DIR / "feedback.sqlite"
PORT = int(os.environ.get("FEEDBACK_PORT", "8081"))
RUN_AS = os.environ.get("FEEDBACK_USER", "nginx")
DOCENT_KEY = os.environ.get("DOCENT_KEY", "").strip()
DOCENT_OK = len(DOCENT_KEY) >= 12
TOKEN = hmac.new(DOCENT_KEY.encode(), b"courseware-docent", hashlib.sha256).hexdigest() if DOCENT_OK else ""
COOKIE = "docent"
MAX_ROWS = 20000
MAX_BODY = 16 * 1024

# What a participant can choose, per kind of place on the page.
CHOICES = {
    "section": {"onduidelijk", "klopt-niet", "goed"},
    "step": {"lukt-niet", "onduidelijk", "goed"},
    "end": {"moeilijk", "ging-wel", "goed"},
}
# The second row are the answers offered before December 2026; kept so older feedback can still be edited.
DURATIONS = {"", "lt45", "45-60", "60-90", "gt90",
             "lt1.5", "1.5-2.5", "2.5-3.5", "gt3.5"}
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
PAGE = re.compile(r"^/[a-z0-9/_-]{0,200}$")
ANCHOR = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
VERSION = re.compile(r"^[0-9a-f]{0,16}$")
# Free text: max length, after trimming.
TEXT_FIELDS = {"anchor_title": 200, "page_title": 200, "quote": 600, "prefix": 64, "suffix": 64,
               "text": 2000, "name": 80}
COLUMNS = ["id", "created", "updated", "page", "page_title", "version", "kind", "anchor", "anchor_title", "pos",
           "choice", "duration", "quote", "prefix", "suffix", "text", "name", "browser", "device", "done"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS feedback (
  id TEXT PRIMARY KEY,               -- random id made by the browser
  created TEXT NOT NULL,             -- UTC, ISO 8601
  updated TEXT NOT NULL,
  page TEXT NOT NULL,                -- path of the course page, /<course>/<workshop>/
  page_title TEXT NOT NULL DEFAULT '',
  version TEXT NOT NULL DEFAULT '',  -- hash of the page the participant saw (build_site.py)
  kind TEXT NOT NULL,                -- section | step | end
  anchor TEXT NOT NULL,              -- id of the part of the page
  anchor_title TEXT NOT NULL DEFAULT '',
  pos INTEGER NOT NULL DEFAULT 0,    -- order of that part on the page
  choice TEXT NOT NULL DEFAULT '',
  duration TEXT NOT NULL DEFAULT '', -- end of the page: how long it took
  quote TEXT NOT NULL DEFAULT '',    -- selected text, with a bit of text before and after
  prefix TEXT NOT NULL DEFAULT '',
  suffix TEXT NOT NULL DEFAULT '',
  text TEXT NOT NULL DEFAULT '',
  name TEXT NOT NULL DEFAULT '',
  browser TEXT NOT NULL,             -- random id per browser, to group one person's feedback
  device TEXT NOT NULL DEFAULT '',   -- touch | mouse
  done INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS feedback_page ON feedback(page, pos);
"""


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@contextmanager
def db():
    """A connection that commits at the end of the block (or rolls back) and closes."""
    con = sqlite3.connect(DB, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        with con:
            yield con
    finally:
        con.close()


def persistent():
    """True when DIR is on a mounted volume (some parent other than / is a mount point)."""
    p = DIR.resolve()
    while p != p.parent:
        if os.path.ismount(p):
            return True
        p = p.parent
    return False


class Limiter:
    """At most `n` events per `window` seconds per key, in memory."""

    def __init__(self, n, window):
        self.n, self.window, self.hits, self.lock = n, window, {}, threading.Lock()

    def allow(self, key):
        t = time.monotonic()
        with self.lock:
            hits = [h for h in self.hits.get(key, []) if t - h < self.window]
            ok = len(hits) < self.n
            if ok:
                hits.append(t)
            self.hits[key] = hits
            if len(self.hits) > 5000:
                self.hits = {k: v for k, v in self.hits.items() if v and t - v[-1] < self.window}
            return ok


WRITES = Limiter(40, 600)
LOGINS = Limiter(10, 600)


def clean(body):
    """Validate a participant's item. Returns (row dict, None) or (None, error)."""
    if not isinstance(body, dict):
        return None, "expected a JSON object"
    row = {}
    for k in ("id", "browser"):
        v = body.get(k)
        if not isinstance(v, str) or not UUID.match(v):
            return None, f"{k}: expected a random id"
        row[k] = v
    kind = body.get("kind")
    if kind not in CHOICES:
        return None, "kind: section, step or end"
    row["kind"] = kind
    for k, pat in (("page", PAGE), ("anchor", ANCHOR), ("version", VERSION)):
        v = body.get(k, "")
        if not isinstance(v, str) or not pat.match(v):
            return None, f"{k}: not valid"
        row[k] = v
    for k, n in TEXT_FIELDS.items():
        v = body.get(k, "")
        if not isinstance(v, str):
            return None, f"{k}: expected text"
        v = v.replace("\x00", "").strip()
        if len(v) > n:
            return None, f"{k}: at most {n} characters"
        row[k] = v
    choice = body.get("choice", "")
    if choice not in CHOICES[kind] | {""}:
        return None, "choice: not valid here"
    row["choice"] = choice
    duration = body.get("duration", "")
    if duration not in DURATIONS or (duration and kind != "end"):
        return None, "duration: not valid"
    row["duration"] = duration
    pos = body.get("pos", 0)
    row["pos"] = pos if isinstance(pos, int) and 0 <= pos < 10000 else 0
    row["device"] = body.get("device") if body.get("device") in ("touch", "mouse") else ""
    if kind == "end" and not choice:
        return None, "choice: required"
    if not (choice or row["text"]):
        return None, "choose something or write something"
    return row, None


def guarded(handler):
    """An unexpected error answers 500 with JSON instead of dropping the connection."""
    def run(self):
        try:
            handler(self)
        except Exception:
            traceback.print_exc()
            try:
                self.fail(500, "server error")
            except Exception:
                pass
    return run


class Handler(BaseHTTPRequestHandler):
    server_version = "feedback"
    sys_version = ""

    # -- helpers -------------------------------------------------------------
    def log_message(self, fmt, *args):
        sys.stderr.write("feedback: %s\n" % (fmt % args))

    def client(self):
        # nginx sends "<what Coolify's proxy sent>, <the proxy>". The entry before the last
        # is the visitor as the proxy saw it, also when a visitor sends their own header.
        parts = [p.strip() for p in self.headers.get("X-Forwarded-For", "").split(",") if p.strip()]
        return parts[-2] if len(parts) >= 2 else (parts[0] if parts else self.client_address[0])

    def send(self, status, body=b"", ctype="application/json; charset=utf-8", headers=()):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def fail(self, status, msg):
        self.send(status, {"error": msg})

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            raise ValueError("too large")
        if not (self.headers.get("Content-Type") or "").startswith("application/json"):
            raise ValueError("expected application/json")
        try:
            return json.loads(self.rfile.read(n) or b"null")
        except json.JSONDecodeError:
            raise ValueError("not JSON")

    def docent(self):
        if not DOCENT_OK:
            return False
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == COOKIE and hmac.compare_digest(v, TOKEN):
                return True
        return False

    def need_docent(self):
        if self.docent():
            return True
        self.fail(401 if DOCENT_OK else 503, "log in" if DOCENT_OK else "DOCENT_KEY is not set")
        return False

    def path_only(self):
        return self.path.split("?", 1)[0]

    def query(self):
        q = {}
        for part in self.path.partition("?")[2].split("&"):
            k, _, v = part.partition("=")
            if k:
                q[unquote_plus(k)] = unquote_plus(v)
        return q

    # -- routes --------------------------------------------------------------
    def do_HEAD(self):
        self.do_GET()

    @guarded
    def do_GET(self):
        p = self.path_only()
        if p == "/feedback/api/health":
            return self.send(200, {"ok": True})
        if p in ("/feedback/", "/feedback"):
            return self.send(200, (HERE / "docent.html").read_bytes(), "text/html; charset=utf-8",
                             [("X-Frame-Options", "DENY")])
        if p in ("/feedback/api/items", "/feedback/api/items.csv"):
            if not self.need_docent():
                return
            page = self.query().get("page")
            with db() as con:
                sql = "SELECT * FROM feedback" + (" WHERE page = ?" if page else "") + " ORDER BY page, pos, created"
                rows = [dict(r) for r in con.execute(sql, (page,) if page else ())]
            if p.endswith(".csv"):
                out = io.StringIO()
                w = csv.DictWriter(out, COLUMNS, extrasaction="ignore")
                w.writeheader()
                for r in rows:
                    # A spreadsheet would run a cell that starts with = + - @ as a formula.
                    w.writerow({k: ("'" + v if isinstance(v, str) and v[:1] in "=+-@\t\r" else v) for k, v in r.items()})
                return self.send(200, "﻿" + out.getvalue(), "text/csv; charset=utf-8",
                                 [("Content-Disposition", 'attachment; filename="feedback.csv"')])
            return self.send(200, {"items": rows, "persistent": persistent()})
        self.fail(404, "not found")

    @guarded
    def do_POST(self):
        p = self.path_only()
        try:
            body = self.body()
        except ValueError as e:
            return self.fail(400, str(e))
        if p == "/feedback/api/items":
            if not WRITES.allow(self.client()):
                return self.fail(429, "too many, try again later")
            row, error = clean(body)
            if error:
                return self.fail(400, error)
            t = now()
            with db() as con:
                # Take the write lock first: the same item can arrive twice at once (a quick second click).
                con.execute("BEGIN IMMEDIATE")
                if con.execute("SELECT count(*) FROM feedback").fetchone()[0] >= MAX_ROWS:
                    return self.fail(507, "full")
                old = con.execute("SELECT browser, page, kind, anchor FROM feedback WHERE id = ?", (row["id"],)).fetchone()
                if old:
                    # Only the same browser may change its own item, and only its answers.
                    if tuple(old) != (row["browser"], row["page"], row["kind"], row["anchor"]):
                        return self.fail(409, "id in use")
                    con.execute("UPDATE feedback SET updated=?, choice=?, duration=?, text=?, name=?, quote=?, prefix=?,"
                                " suffix=? WHERE id=?", (t, row["choice"], row["duration"], row["text"], row["name"],
                                                         row["quote"], row["prefix"], row["suffix"], row["id"]))
                    return self.send(200, {"id": row["id"]})
                cols = [c for c in COLUMNS if c in row]
                con.execute(f"INSERT INTO feedback ({', '.join(cols)}, created, updated) VALUES "
                            f"({', '.join('?' for _ in cols)}, ?, ?)", [row[c] for c in cols] + [t, t])
            self.log_message("new %s on %s#%s", row["kind"], row["page"], row["anchor"])
            return self.send(201, {"id": row["id"]})
        if p == "/feedback/api/login":
            if not DOCENT_OK:
                return self.fail(503, "DOCENT_KEY is not set")
            if not LOGINS.allow(self.client()):
                return self.fail(429, "too many tries, wait ten minutes")
            key = body.get("key") if isinstance(body, dict) else None
            if not isinstance(key, str) or not hmac.compare_digest(key.strip().encode(), DOCENT_KEY.encode()):
                return self.fail(403, "wrong key")
            return self.send(200, {"ok": True}, headers=[(
                "Set-Cookie", f"{COOKIE}={TOKEN}; Path=/feedback/; Max-Age=2592000; Secure; HttpOnly; SameSite=Strict")])
        if p == "/feedback/api/logout":
            return self.send(200, {"ok": True}, headers=[(
                "Set-Cookie", f"{COOKIE}=; Path=/feedback/; Max-Age=0; Secure; HttpOnly; SameSite=Strict")])
        self.fail(404, "not found")

    def item_id(self):
        m = re.match(r"^/feedback/api/items/([0-9a-f-]{36})$", self.path_only())
        return m.group(1) if m and UUID.match(m.group(1)) else None

    @guarded
    def do_PATCH(self):
        i = self.item_id()
        if not i:
            return self.fail(404, "not found")
        if not self.need_docent():
            return
        try:
            body = self.body()
        except ValueError as e:
            return self.fail(400, str(e))
        if not isinstance(body, dict) or not isinstance(body.get("done"), bool):
            return self.fail(400, "expected {\"done\": true|false}")
        with db() as con:
            n = con.execute("UPDATE feedback SET done = ? WHERE id = ?", (int(body["done"]), i)).rowcount
        self.send(200 if n else 404, {"id": i, "done": body["done"]} if n else {"error": "not found"})

    @guarded
    def do_DELETE(self):
        i = self.item_id()
        if not i:
            return self.fail(404, "not found")
        if not self.need_docent():
            return
        with db() as con:
            n = con.execute("DELETE FROM feedback WHERE id = ?", (i,)).rowcount
        self.send(200 if n else 404, {"id": i} if n else {"error": "not found"})


def setup():
    DIR.mkdir(parents=True, exist_ok=True)
    if os.getuid() == 0:
        # Started as root by the container: hand the data directory to the nginx user and run as that.
        import pwd
        pw = pwd.getpwnam(RUN_AS)
        for f in [DIR, *DIR.iterdir()]:
            os.chown(f, pw.pw_uid, pw.pw_gid)
        os.setgroups([])
        os.setgid(pw.pw_gid)
        os.setuid(pw.pw_uid)
    with db() as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript(SCHEMA)


def main():
    setup()
    where = "on a mounted volume" if persistent() else "NOT on a mounted volume: lost at the next redeploy"
    print(f"feedback: listening on 127.0.0.1:{PORT}, data in {DB} ({where}); "
          f"instructor login {'on' if DOCENT_OK else 'off (DOCENT_KEY missing or shorter than 12)'}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
