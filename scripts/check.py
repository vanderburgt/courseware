#!/usr/bin/env python3
"""Check the repository. Exit 1 on any error; warnings are printed but pass.

- course.toml / workshop.toml: required keys, listed workshops exist, nothing unlisted
- skills: SKILL.md frontmatter (name = folder, lowercase-hyphen, one-line description),
  unique names, shared skills referenced by courses exist
- scripts: executables are executable, bash scripts pass `bash -n`, Python compiles
- site: builds, every data-include filled, every local src/href resolves
- server/cloud-init.yaml: under Hetzner's 32 KiB, valid schema (when cloud-init is installed)
- bin/courseware: replaces the cloud-init's placeholder AGENTS.md, reinstall keeps notes, uninstall,
  in a throwaway HOME
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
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
