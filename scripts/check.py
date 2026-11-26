#!/usr/bin/env python3
"""Check the repository. Exit 1 on any error; warnings are printed but pass.

- course.toml / workshop.toml: required keys, listed workshops exist, nothing unlisted
- skills: SKILL.md frontmatter (name = folder, lowercase-hyphen, one-line description),
  unique names, shared skills referenced by courses exist
- scripts: executables are executable, bash scripts pass `bash -n`, Python compiles
- site: builds, every data-include filled, every local src/href resolves
- site access key (deploy/): with nginx installed, the real config with a test key: only the key
  opens pages, files and images, the link sets the cookie, a missing or bad SITE_KEY locks everything
- server/cloud-init.yaml: under Hetzner's 32 KiB, valid schema (when cloud-init is installed)
- bin/courseware: replaces the cloud-init's placeholder AGENTS.md, reinstall keeps notes, uninstall,
  in a throwaway HOME
"""
import http.client
import os
import re
import socket
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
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
            if ws.get("kind") not in ("self-study", "live"):
                err(f"{rel}/workshops/{w}/workshop.toml: kind must be self-study or live")
            if "highlight" in ws and not isinstance(ws["highlight"], bool):
                err(f"{rel}/workshops/{w}/workshop.toml: highlight must be true or false")
            if not (wd / "site" / "index.html").is_file():
                err(f"{rel}/workshops/{w}: no site/index.html")
        for wd in sorted((d / "workshops").glob("*/")):
            if wd.name not in listed:
                warn(f"{rel}/workshops/{wd.name} is not listed in course.toml, so not published")


def check_scripts():
    exe = list((REPO / "bin").glob("*")) + list(REPO.glob("skills/*/bin/*")) + list(REPO.glob("courses/*/skills/*/bin/*"))
    exe += list(REPO.glob("skills/*/scripts/*.sh")) + list(REPO.glob("courses/*/skills/*/scripts/*.sh"))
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
        for page in out.rglob("*.html"):
            rel = page.relative_to(out)
            text = page.read_text(encoding="utf-8")
            if re.search(r'data-include="[^"]+"[^>]*></pre>', text):
                err(f"site {rel}: an empty data-include")
            p = Refs()
            p.feed(text)
            for ref in p.refs:
                if re.match(r"^([a-z][a-z0-9+.-]*:|//|#)", ref, re.I):
                    continue
                target = (page.parent / ref.split("#")[0].split("?")[0]).resolve()
                if target.is_dir():
                    target = target / "index.html"
                if not target.exists():
                    err(f"site {rel}: broken local link '{ref}'")
    except SystemExit as e:
        err(str(e))
    finally:
        shutil.rmtree(out, ignore_errors=True)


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


def check_site_gate():
    nginx = os.environ.get("NGINX") or shutil.which("nginx") or next(
        (p for p in ("/usr/sbin/nginx",) if os.access(p, os.X_OK)), None)
    if not nginx:
        warn("site gate: nginx is not installed here, so the access key was not tested")
        return
    tmp = Path(tempfile.mkdtemp(prefix="courseware-gate-"))
    deploy = REPO / "deploy"
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    site = (deploy / "nginx.conf").read_text()
    for a, b in (("/etc/nginx/site-key.conf", f"{tmp}/site-key.conf"), ("/etc/nginx/snippets/", f"{deploy}/"),
                 ("/usr/share/nginx/gate", str(deploy)), ("/usr/share/nginx/html", f"{tmp}/dist"),
                 ("listen 80;", f"listen 127.0.0.1:{port};")):
        if a not in site:
            err(f"site gate: deploy/nginx.conf no longer has '{a}'")
        site = site.replace(a, b)
    (tmp / "site.conf").write_text(site)
    (tmp / "nginx.conf").write_text(
        f"pid {tmp}/nginx.pid;\nevents {{}}\nhttp {{\n"
        "  types { text/html html; image/png png; image/jpeg jpg; image/svg+xml svg; }\n"
        "  default_type application/octet-stream;\n  access_log off;\n"
        + "".join(f"  {d}_temp_path {tmp}/{d};\n" for d in ("client_body", "proxy", "fastcgi", "uwsgi", "scgi"))
        + f"  include {tmp}/site.conf;\n}}\n")
    proc = None

    def stop():
        if proc and proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)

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
        for _ in range(50):
            if proc.poll() is not None:
                err(f"site gate: nginx did not start: {proc.stderr.read().strip()}")
                return False
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                return True
            except OSError:
                time.sleep(0.1)
        err("site gate: nginx did not listen")
        return False

    def get(path, cookie=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.request("GET", path, headers={"Cookie": f"toegang={cookie}"} if cookie is not None else {})
        r = c.getresponse()
        body = r.read()
        c.close()
        return r.status, r.headers, body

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
        for bad in ("", "kort", 'een "sleutel"; }', "met spatie erin"):
            if start(bad):
                expect(f"SITE_KEY {bad!r}, the link", get(f"/?toegang={bad}".replace(" ", "+").replace('"', "%22"))[0], 401)
                expect(f"SITE_KEY {bad!r}, an empty cookie", get("/", "")[0], 401)
    finally:
        stop()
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
            run("install", course, "--harness", "claude,agents,codex,hermes")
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
            if not (home / ".codex" / "AGENTS.md").is_symlink():
                err(f"install {course}: ~/.codex/AGENTS.md not linked")
            if not (home / ".local" / "bin" / "courseware").is_symlink():
                err(f"install {course}: courseware not linked into ~/.local/bin")
            agents.write_text(text + "\nmy own note\n", encoding="utf-8")
            run("install", course, "--harness", "claude,agents,codex,hermes")
            if "my own note" not in agents.read_text(encoding="utf-8"):
                err(f"reinstall {course}: participant notes were lost")
            run("uninstall")
            left = [p for h in (".claude/skills", ".agents/skills", ".hermes/skills") for p in (home / h).glob("*")]
            if left or "courseware:begin" in agents.read_text(encoding="utf-8"):
                err(f"uninstall {course}: left {left or 'the AGENTS.md block'}")
    finally:
        shutil.rmtree(home, ignore_errors=True)


def main():
    names = check_skills()
    check_courses(names)
    check_scripts()
    check_site()
    check_site_gate()
    check_cloud_init()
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
