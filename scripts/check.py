#!/usr/bin/env python3
"""Check the repository. Exit 1 on any error; warnings are printed but pass.

- course.toml / workshop.toml: required keys, listed workshops exist, nothing unlisted
- skills: SKILL.md frontmatter (name = folder, lowercase-hyphen, one-line description),
  unique names, shared skills referenced by courses exist
- scripts: executables are executable, bash scripts pass `bash -n`, Python compiles
- site: builds, every data-include filled, every local src/href resolves
- site access key (deploy/): with nginx installed, the real config with a test key: only the key
  opens pages, files, images and the feedback service, the link sets the cookie, a missing or bad
  SITE_KEY locks everything
- feedback service (feedback/server.py): accepts valid feedback only, lets a browser change only its
  own, rate limit, instructor login, list, CSV, done, delete; without DOCENT_KEY nobody reads
- server/cloud-init.yaml: under Hetzner's 32 KiB, valid schema (when cloud-init is installed)
- bin/courseware: replaces the cloud-init's placeholder AGENTS.md, reinstall keeps notes, uninstall,
  in a throwaway HOME
"""
import http.client
import json
import os
import pwd
import re
import socket
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
import uuid
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import build_site  # noqa: E402

errors, warnings = [], []
err = errors.append
warn = warnings.append
NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def toml(path):
    try:
        with path.open("rb") as f:
            return tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError) as e:
        err(f"{path.relative_to(REPO)}: {e}")
        return {}


def frontmatter(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        return None
    meta = {}
    for line in m.group(1).splitlines():
        k, sep, v = line.partition(":")
        if sep and not line.startswith((" ", "\t")):
            meta[k.strip()] = v.strip()
    return meta


def check_skills():
    seen = {}
    dirs = sorted((REPO / "skills").glob("*/")) + sorted((REPO / "courses").glob("*/skills/*/"))
    for d in dirs:
        rel = d.relative_to(REPO)
        skill = d / "SKILL.md"
        if not skill.is_file():
            err(f"{rel}: no SKILL.md")
            continue
        meta = frontmatter(skill)
        if meta is None:
            err(f"{rel}/SKILL.md: no frontmatter")
            continue
        name, desc = meta.get("name", ""), meta.get("description", "")
        if name != d.name:
            err(f"{rel}/SKILL.md: name '{name}' differs from folder '{d.name}'")
        if not NAME.match(name) or len(name) > 64:
            err(f"{rel}/SKILL.md: name must be lowercase words joined by hyphens, max 64")
        if not desc or desc in (">", "|", ">-", "|-") or len(desc) > 1024:
            err(f"{rel}/SKILL.md: description must be one line of 1-1024 characters")
        if name in seen:
            err(f"skill name '{name}' used twice: {seen[name]} and {rel}")
        seen[name] = rel
    return seen


def check_courses(skill_names):
    shared = {p.name for p in (REPO / "skills").glob("*/") if (p / "SKILL.md").is_file()}
    used = set()
    for d in sorted((REPO / "courses").glob("*/")):
        rel = d.relative_to(REPO)
        if not (d / "course.toml").is_file():
            err(f"{rel}: no course.toml")
            continue
        if not NAME.match(d.name):
            err(f"{rel}: course folder must be lowercase words joined by hyphens")
        c = toml(d / "course.toml")
        for key in ("title", "language", "summary", "workshops"):
            if key not in c:
                err(f"{rel}/course.toml: missing '{key}'")
        for i, o in enumerate(c.get("outcomes", []), 1):
            if not isinstance(o, dict) or not o.get("title") or set(o) - {"title", "text"}:
                err(f"{rel}/course.toml: outcome {i} needs a title (and optionally a text), nothing else")
        if not (d / "workspace.md").is_file():
            err(f"{rel}: no workspace.md (the participant's AGENTS.md block)")
        used |= set(c.get("skills", {}).get("shared", []))
        for s in c.get("skills", {}).get("shared", []):
            if s not in shared:
                err(f"{rel}/course.toml: shared skill '{s}' not in skills/")
        listed = c.get("workshops", [])
        for w in listed:
            wd = d / "workshops" / w
            if not (wd / "workshop.toml").is_file():
                err(f"{rel}: workshop '{w}' has no workshops/{w}/workshop.toml")
                continue
            ws = toml(wd / "workshop.toml")
            for key in ("title", "kind", "duration", "summary"):
                if key not in ws:
                    err(f"{rel}/workshops/{w}/workshop.toml: missing '{key}'")
            if ws.get("kind") not in ("self-study", "live", "instructor"):
                err(f"{rel}/workshops/{w}/workshop.toml: kind must be self-study, live or instructor")
            if "highlight" in ws and not isinstance(ws["highlight"], bool):
                err(f"{rel}/workshops/{w}/workshop.toml: highlight must be true or false")
            if not (wd / "site" / "index.html").is_file():
                err(f"{rel}/workshops/{w}: no site/index.html")
        for wd in sorted((d / "workshops").glob("*/")):
            if wd.name not in listed:
                warn(f"{rel}/workshops/{wd.name} is not listed in course.toml, so not published")
    # A shared skill no course lists reaches no participant: that is how the list was once lost unnoticed.
    for s in sorted(shared - used):
        err(f"skills/{s}: no course.toml lists it under [skills] shared, so no participant gets it")


def check_scripts():
    exe = list((REPO / "bin").glob("*")) + list(REPO.glob("skills/*/bin/*")) + list(REPO.glob("courses/*/skills/*/bin/*"))
    exe += list(REPO.glob("skills/*/scripts/*.sh")) + list(REPO.glob("courses/*/skills/*/scripts/*.sh"))
    exe += [REPO / "scripts" / "dryrun.py"] + list(REPO.glob("scripts/dryrun/*.sh"))
    for f in exe:
        rel = f.relative_to(REPO)
        if not os.access(f, os.X_OK):
            err(f"{rel}: not executable (chmod +x)")
        first = f.read_text(encoding="utf-8", errors="replace").split("\n", 1)[0]
        if "bash" in first or f.suffix == ".sh":
            r = subprocess.run(["bash", "-n", str(f)], capture_output=True, text=True)
            if r.returncode:
                err(f"{rel}: bash -n: {r.stderr.strip()}")
        elif "python" in first:
            r = subprocess.run([sys.executable, "-c", "import ast,sys; ast.parse(open(sys.argv[1]).read())", str(f)],
                               capture_output=True, text=True)
            if r.returncode:
                err(f"{rel}: {r.stderr.strip().splitlines()[-1]}")


class Refs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []

    def handle_starttag(self, tag, attrs):
        for k, v in attrs:
            if k in ("src", "href") and v:
                self.refs.append(v)


def check_site():
    out = Path(tempfile.mkdtemp(prefix="courseware-site-"))
    try:
        build_site.build(out)
        instructor = {(slug, w) for slug, _, workshops in build_site.courses()
                      for w, ws in workshops if ws.get("kind") == "instructor"}
        for page in out.rglob("*.html"):
            rel = page.relative_to(out)
            text = page.read_text(encoding="utf-8")
            if re.search(r'data-include="[^"]+"[^>]*></pre>', text):
                err(f"site {rel}: an empty data-include")
            if len(rel.parts) > 2 and rel.parts[:2] not in instructor and "/feedback/static/feedback.js" not in text:
                err(f"site {rel}: the feedback script was not added")
            if len(rel.parts) == 2 and any(f'href="{w}/"' in text for c, w in instructor if c == rel.parts[0]):
                err(f"site {rel}: the course page lists an instructor page")
            p = Refs()
            p.feed(text)
            for ref in p.refs:
                if re.match(r"^([a-z][a-z0-9+.-]*:|//|#)", ref, re.I):
                    continue
                path = ref.split("#")[0].split("?")[0]
                if path == "/feedback/":    # the instructor's list, served by feedback/server.py
                    continue
                target = (out / path.lstrip("/") if path.startswith("/") else page.parent / path).resolve()
                if target.is_dir():
                    target = target / "index.html"
                if not target.exists():
                    err(f"site {rel}: broken local link '{ref}'")
    except SystemExit as e:
        err(str(e))
    finally:
        shutil.rmtree(out, ignore_errors=True)


def check_pi_extension():
    """The decisions of the pi permission extension, in Node (which runs the TypeScript file as it is)."""
    node = shutil.which("node")
    version = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip() if node else ""
    m = re.match(r"v(\d+)\.(\d+)", version)
    if not m or (int(m.group(1)), int(m.group(2))) < (22, 18):
        warn(f"node 22.18 or newer not installed here ({version or 'no node'}): the pi permission extension was not tested")
        return
    r = subprocess.run([node, str(REPO / "scripts" / "test_pi_gate.mjs")], capture_output=True, text=True)
    if r.returncode:
        err("pi permission extension: " + " | ".join((r.stdout + r.stderr).strip().splitlines()[-5:]))


def check_cloud_init():
    f = REPO / "server" / "cloud-init.yaml"
    if f.stat().st_size > 32 * 1024:
        err("server/cloud-init.yaml: larger than Hetzner's 32 KiB user-data limit")
    text = f.read_text(encoding="utf-8")
    if not text.startswith("#cloud-config\n"):
        err("server/cloud-init.yaml: first line must be #cloud-config")
    if "<!-- courseware:bootstrap" not in text:
        err("server/cloud-init.yaml: the placeholder AGENTS.md lacks the marker bin/courseware replaces")
    if shutil.which("cloud-init"):
        r = subprocess.run(["cloud-init", "schema", "-c", str(f)], capture_output=True, text=True)
        if r.returncode:
            err("server/cloud-init.yaml: " + (r.stdout + r.stderr).strip().splitlines()[-1])
    else:
        warn("cloud-init not installed here: schema of server/cloud-init.yaml not checked")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_port(port, proc, what):
    for _ in range(50):
        if proc.poll() is not None:
            err(f"{what} did not start: {proc.stderr.read().strip()}")
            return False
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            return True
        except OSError:
            time.sleep(0.1)
    err(f"{what} did not listen")
    return False


def request(port, method, path, body=None, headers=None):
    """(status, headers, body bytes); a dict body is sent as JSON."""
    headers = dict(headers or {})
    if isinstance(body, (dict, list)):
        body = json.dumps(body).encode()
        headers.setdefault("Content-Type", "application/json")
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request(method, path, body=body, headers=headers)
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status, r.headers, data


def start_feedback(data_dir, port, docent_key):
    env = dict(os.environ, FEEDBACK_DIR=str(data_dir), FEEDBACK_PORT=str(port), DOCENT_KEY=docent_key,
               FEEDBACK_USER=pwd.getpwuid(os.getuid()).pw_name)
    proc = subprocess.Popen([sys.executable, "-I", str(REPO / "feedback" / "server.py")], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    return proc if wait_port(port, proc, "feedback service") else None


def stop_proc(proc):
    if proc and proc.poll() is None:
        proc.terminate()
        proc.wait(timeout=10)


def check_feedback():
    tmp = Path(tempfile.mkdtemp(prefix="courseware-feedback-"))
    port = free_port()
    proc = start_feedback(tmp / "data", port, "test-docent-sleutel")

    def expect(what, got, want):
        if got != want:
            err(f"feedback: {what}: got {got}, expected {want}")

    def call(method, path, body=None, cookie=None, xff="10.0.0.1, 172.16.0.1", ctype=None):
        h = {"X-Forwarded-For": xff}
        if cookie:
            h["Cookie"] = cookie
        if ctype:
            h["Content-Type"] = ctype
        return request(port, method, path, body, h)

    new = lambda: str(uuid.uuid4())  # noqa: E731
    me, other = new(), new()
    item = {"id": new(), "browser": me, "page": "/cursus/prep/", "page_title": "Prep", "version": "0123abcd",
            "kind": "section", "anchor": "h1", "anchor_title": "De computer", "pos": 1, "choice": "onduidelijk",
            "text": "Wat is een processor?", "quote": "Elke computer bestaat uit lagen.", "prefix": "", "suffix": "",
            "name": "", "device": "mouse"}
    try:
        if not proc:
            return
        expect("health", call("GET", "/feedback/api/health")[0], 200)
        expect("new feedback", call("POST", "/feedback/api/items", item)[0], 201)
        expect("the same browser changes its own", call("POST", "/feedback/api/items", dict(item, text="=1+1"))[0], 200)
        expect("another browser with the same id", call("POST", "/feedback/api/items", dict(item, browser=other))[0], 409)
        # Quick clicks: the same new item several times at once is saved once, then updated. The race
        # shows in a few percent of tries, hence 30 rounds; a dropped connection counts as a failure.
        def racer(race, n):
            try:
                return call("POST", "/feedback/api/items", race, xff=f"10.5.{n}.1, 172.16.0.1")[0]
            except (OSError, http.client.HTTPException) as e:
                return type(e).__name__
        bad = []
        for n in range(30):
            race = dict(item, id=new(), page="/cursus/race/")
            with ThreadPoolExecutor(8) as pool:
                codes = sorted(pool.map(lambda _: racer(race, n), range(8)), key=str)
            if codes != [200] * 7 + [201]:
                bad.append(codes)
        expect("the same item eight times at once, rounds that went wrong", bad[:2], [])
        for what, bad in (("an unknown kind", {"kind": "x"}), ("a choice of another kind", {"choice": "moeilijk"}),
                          ("a page outside the site", {"page": "/../etc"}), ("an id that is not random", {"id": "1"}),
                          ("nothing chosen or written", {"choice": "", "text": "  "}),
                          ("a duration outside the end question", {"duration": "lt1.5"}),
                          ("too much text", {"text": "x" * 2001}), ("text that is not text", {"name": 5})):
            expect(f"refuses {what}", call("POST", "/feedback/api/items", {**item, "id": new(), **bad})[0], 400)
        expect("refuses a form post", call("POST", "/feedback/api/items", json.dumps(item).encode(),
                                           ctype="application/x-www-form-urlencoded")[0], 400)
        end = {"id": new(), "browser": me, "page": "/cursus/prep/", "kind": "end", "anchor": "einde",
               "choice": "goed", "duration": "1.5-2.5"}
        expect("the end question", call("POST", "/feedback/api/items", end)[0], 201)
        expect("the end question without a face", call("POST", "/feedback/api/items",
                                                       dict(end, id=new(), choice="", text="hoi"))[0], 400)
        expect("list without logging in", call("GET", "/feedback/api/items")[0], 401)
        expect("list with a made-up cookie", call("GET", "/feedback/api/items", cookie="docent=abc")[0], 401)
        expect("log in with a wrong key", call("POST", "/feedback/api/login", {"key": "fout"})[0], 403)
        status, headers, _ = call("POST", "/feedback/api/login", {"key": " test-docent-sleutel "})
        set_cookie = headers.get("Set-Cookie") or ""
        cookie = set_cookie.split(";")[0]
        expect("log in", (status, cookie.startswith("docent="), "HttpOnly" in set_cookie, "SameSite=Strict" in set_cookie),
               (200, True, True, True))
        if "test-docent-sleutel" in set_cookie:
            err("feedback: the cookie holds the key itself")
        status, _, body = call("GET", "/feedback/api/items?page=/cursus/prep/", cookie=cookie)
        items = json.loads(body).get("items", []) if status == 200 else []
        expect("list", (status, len(items)), (200, 2))
        got = next((i for i in items if i["id"] == item["id"]), {})
        expect("stored as sent", (got.get("text"), got.get("quote"), got.get("anchor_title"), got.get("done")),
               ("=1+1", item["quote"], "De computer", 0))
        status, _, body = call("GET", "/feedback/api/items.csv", cookie=cookie)
        expect("CSV, a formula is defused", (status, "'=1+1" in body.decode("utf-8-sig")), (200, True))
        expect("mark done", call("PATCH", f"/feedback/api/items/{item['id']}", {"done": True}, cookie=cookie)[0], 200)
        expect("mark done without logging in", call("PATCH", f"/feedback/api/items/{item['id']}", {"done": False})[0], 401)
        expect("delete without logging in", call("DELETE", f"/feedback/api/items/{end['id']}")[0], 401)
        expect("delete", call("DELETE", f"/feedback/api/items/{end['id']}", cookie=cookie)[0], 200)
        status, _, body = call("GET", "/feedback/api/items?page=/cursus/prep/", cookie=cookie)
        items = json.loads(body).get("items", []) if status == 200 else []
        expect("after done and delete", [(i["id"], i["done"]) for i in items], [(item["id"], 1)])
        status, _, body = call("GET", "/feedback/")
        expect("the instructor's page", (status, b"<title>Feedback</title>" in body), (200, True))
        codes = [call("POST", "/feedback/api/items", dict(item, id=new()), xff="10.9.9.9, 172.16.0.1")[0]
                 for _ in range(41)]
        expect("rate limit, 40 per 10 minutes", (codes[39], codes[40]), (201, 429))
        expect("rate limit with a made-up X-Forwarded-For", call(
            "POST", "/feedback/api/items", dict(item, id=new()), xff="1.1.1.1, 10.9.9.9, 172.16.0.1")[0], 429)
        stop_proc(proc)
        proc = start_feedback(tmp / "data", port, "")
        if proc:
            expect("without DOCENT_KEY, list", call("GET", "/feedback/api/items", cookie=cookie)[0], 503)
            expect("without DOCENT_KEY, log in", call("POST", "/feedback/api/login", {"key": ""})[0], 503)
            expect("without DOCENT_KEY, feedback still comes in", call(
                "POST", "/feedback/api/items", dict(item, id=new()), xff="10.7.7.7, 172.16.0.1")[0], 201)
    finally:
        stop_proc(proc)
        shutil.rmtree(tmp, ignore_errors=True)


def check_site_gate():
    nginx = os.environ.get("NGINX") or shutil.which("nginx") or next(
        (p for p in ("/usr/sbin/nginx",) if os.access(p, os.X_OK)), None)
    if not nginx:
        warn("site gate: nginx is not installed here, so the access key was not tested")
        return
    tmp = Path(tempfile.mkdtemp(prefix="courseware-gate-"))
    deploy = REPO / "deploy"
    port, fb_port = free_port(), free_port()
    site = (deploy / "nginx.conf").read_text()
    for a, b in (("/etc/nginx/site-key.conf", f"{tmp}/site-key.conf"), ("/etc/nginx/snippets/", f"{deploy}/"),
                 ("/usr/share/nginx/gate", str(deploy)), ("/usr/share/nginx/html", f"{tmp}/dist"),
                 ("listen 80;", f"listen 127.0.0.1:{port};"),
                 ("proxy_pass http://127.0.0.1:8081;", f"proxy_pass http://127.0.0.1:{fb_port};")):
        if a not in site:
            err(f"site gate: deploy/nginx.conf no longer has '{a}'")
        site = site.replace(a, b)
    (tmp / "site.conf").write_text(site)
    (tmp / "nginx.conf").write_text(
        f"pid {tmp}/nginx.pid;\nevents {{}}\nhttp {{\n"
        "  types { text/html html; image/png png; image/jpeg jpg; image/svg+xml svg; text/css css;"
        " application/javascript js; }\n"
        "  default_type application/octet-stream;\n  access_log off;\n"
        + "".join(f"  {d}_temp_path {tmp}/{d};\n" for d in ("client_body", "proxy", "fastcgi", "uwsgi", "scgi"))
        + f"  include {tmp}/site.conf;\n}}\n")
    proc = None
    feedback = start_feedback(tmp / "feedback", fb_port, "test-docent-sleutel")

    def stop():
        stop_proc(proc)

    def start(key):
        nonlocal proc
        stop()
        env = dict(os.environ, SITE_KEY=key, SITE_KEY_CONF=f"{tmp}/site-key.conf")
        r = subprocess.run(["sh", str(deploy / "40-site-key.sh")], env=env, capture_output=True, text=True)
        if r.returncode:
            err(f"site gate: 40-site-key.sh failed: {r.stderr.strip()}")
            return False
        proc = subprocess.Popen([nginx, "-p", str(tmp), "-c", str(tmp / "nginx.conf"), "-e", "stderr",
                                 "-g", "daemon off;"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        return wait_port(port, proc, "site gate: nginx")

    def get(path, cookie=None):
        return request(port, "GET", path, headers={"Cookie": f"toegang={cookie}"} if cookie is not None else {})

    def expect(what, got, want):
        if got != want:
            err(f"site gate: {what}: got {got}, expected {want}")

    key = "test-sleutel-42"
    try:
        build_site.build(tmp / "dist")
        image = "/" + next(p for p in (tmp / "dist").rglob("*") if p.suffix in (".png", ".jpg")).relative_to(
            tmp / "dist").as_posix()
        paths = ["/", "/ai-coding-voor-onderzoek/setup/", "/server/cloud-init.yaml", image]
        if start(key):
            for path in paths:
                status, headers, body = get(path)
                expect(f"{path} without the key", status, 401)
                if b"Cursusmateriaal" not in body:
                    err(f"site gate: {path} without the key does not show the password page")
                expect(f"{path} without the key, X-Robots-Tag", headers.get("X-Robots-Tag"), "noindex, nofollow")
                expect(f"{path} with the key", get(path, key)[0], 200)
                expect(f"{path} with a wrong cookie", get(path, "test-sleutel-43")[0], 401)
                expect(f"{path} with the key in capitals (nginx maps ignore case)", get(path, key.upper())[0], 200)
            status, headers, _ = get("/?toegang=" + key)
            expect("the link", (status, headers.get("Location")), (302, "/"))
            cookie = headers.get("Set-Cookie") or ""
            if not (cookie.startswith(f"toegang={key};") and "HttpOnly" in cookie and "Secure" in cookie):
                err(f"site gate: the link sets '{cookie}'")
            status, headers, _ = get("/ai-coding-voor-onderzoek/prep/?toegang=%20TEST-Sleutel-42+")
            expect("typed with capitals and spaces", (status, headers.get("Location")),
                   (302, "/ai-coding-voor-onderzoek/prep/"))
            expect("typed with capitals and spaces, cookie", (headers.get("Set-Cookie") or "").split(";")[0],
                   f"toegang={key}")
            expect("a wrong password", get("/?toegang=test-sleutel-43")[0], 401)
            expect("the password page itself", get("/toegang.html", key)[0], 404)
            expect("text files with the key", get("/server/cloud-init.yaml", key)[1].get("Content-Type"),
                   "text/plain; charset=utf-8")
            status, _, body = get("/robots.txt")
            expect("robots.txt", (status, b"Disallow: /" in body), (200, True))
            # The feedback service and its files, behind the same key.
            fb = {"id": str(uuid.uuid4()), "browser": str(uuid.uuid4()), "page": "/ai-coding-voor-onderzoek/prep/",
                  "kind": "section", "anchor": "h1", "choice": "goed"}
            status, _, body = request(port, "POST", "/feedback/api/items", fb)
            expect("feedback without the key", (status, b"Cursusmateriaal" in body), (401, True))
            if feedback:
                status, _, body = request(port, "POST", "/feedback/api/items", fb, {"Cookie": f"toegang={key}"})
                expect("feedback with the key", (status, body), (201, json.dumps({"id": fb["id"]}).encode()))
                status, _, body = get("/feedback/", key)
                expect("the instructor's page with the key", (status, b"<title>Feedback</title>" in body), (200, True))
                status, _, body = get("/feedback/api/items", key)
                expect("the list with only the site key", (status, b"log in" in body), (401, True))
            for path in ("/feedback/", "/feedback/static/feedback.js"):
                expect(f"{path} without the key", get(path)[0], 401)
            status, headers, _ = get("/feedback/static/feedback.js", key)
            expect("the feedback script with the key",
                   (status, (headers.get("Content-Type") or "").split(";")[0]), (200, "application/javascript"))
        for bad in ("", "kort", 'een "sleutel"; }', "met spatie erin"):
            if start(bad):
                expect(f"SITE_KEY {bad!r}, the link", get(f"/?toegang={bad}".replace(" ", "+").replace('"', "%22"))[0], 401)
                expect(f"SITE_KEY {bad!r}, an empty cookie", get("/", "")[0], 401)
    finally:
        stop()
        stop_proc(feedback)
        shutil.rmtree(tmp, ignore_errors=True)


def check_installer():
    home = Path(tempfile.mkdtemp(prefix="courseware-home-"))
    env = dict(os.environ, HOME=str(home), PATH=f"{home}/.local/bin:{os.environ.get('PATH', '')}")
    cli = [sys.executable, str(REPO / "bin" / "courseware")]

    def run(*args):
        r = subprocess.run(cli + list(args), capture_output=True, text=True, env=env)
        if r.returncode:
            err(f"courseware {' '.join(args)}: {(r.stderr or r.stdout).strip()}")
        return r

    try:
        for d in sorted((REPO / "courses").glob("*/course.toml")):
            course = d.parent.name
            agents = home / "work" / "AGENTS.md"
            agents.parent.mkdir(parents=True, exist_ok=True)
            agents.write_text("<!-- courseware:bootstrap - replaced -->\n# Workspace not set up yet\n")
            run("install", course, "--harness", "claude,agents,codex,hermes,pi")
            text = agents.read_text(encoding="utf-8") if agents.is_file() else ""
            if "<!-- courseware:begin" not in text or "{{" in text:
                err(f"install {course}: AGENTS.md block missing or placeholders left")
            if "courseware:bootstrap" in text:
                err(f"install {course}: the cloud-init's placeholder AGENTS.md was not replaced")
            if (home / "work" / "CLAUDE.md").read_text() != "@AGENTS.md\n":
                err(f"install {course}: CLAUDE.md should import AGENTS.md")
            c = tomllib.loads(d.read_text())
            names = set(c.get("skills", {}).get("shared", [])) | {p.name for p in d.parent.glob("skills/*/")}
            for h in (".claude/skills", ".agents/skills", ".hermes/skills"):
                got = {p.name for p in (home / h).iterdir()} if (home / h).is_dir() else set()
                if got != names:
                    err(f"install {course}: ~/{h} has {sorted(got)}, expected {sorted(names)}")
            want = {f.name for f in (REPO / "harness" / "pi" / "extensions").glob("*.ts")}
            ext = home / ".pi" / "agent" / "extensions"
            got = {f.name for f in ext.iterdir() if f.is_symlink() and f.exists()} if ext.is_dir() else set()
            if not want or got != want:
                err(f"install {course}: ~/.pi/agent/extensions has {sorted(got)}, expected {sorted(want)}")
            if not (home / ".codex" / "AGENTS.md").is_symlink():
                err(f"install {course}: ~/.codex/AGENTS.md not linked")
            if not (home / ".local" / "bin" / "courseware").is_symlink():
                err(f"install {course}: courseware not linked into ~/.local/bin")
            agents.write_text(text + "\nmy own note\n", encoding="utf-8")
            run("install", course, "--harness", "claude,agents,codex,hermes,pi")
            if "my own note" not in agents.read_text(encoding="utf-8"):
                err(f"reinstall {course}: participant notes were lost")
            run("uninstall")
            left = [p for h in (".claude/skills", ".agents/skills", ".hermes/skills", ".pi/agent/extensions") for p in (home / h).glob("*")]
            if left or "courseware:begin" in agents.read_text(encoding="utf-8"):
                err(f"uninstall {course}: left {left or 'the AGENTS.md block'}")
    finally:
        shutil.rmtree(home, ignore_errors=True)


def main():
    names = check_skills()
    check_courses(names)
    check_scripts()
    check_site()
    check_feedback()
    check_site_gate()
    check_cloud_init()
    check_pi_extension()
    check_installer()
    for w in warnings:
        print(f"warn  {w}")
    for e in errors:
        print(f"ERROR {e}")
    courses = len(list((REPO / "courses").glob("*/course.toml")))
    print(f"{'FAILED' if errors else 'ok'}: {courses} courses, {len(names)} skills, "
          f"{len(errors)} errors, {len(warnings)} warnings")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
