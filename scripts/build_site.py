#!/usr/bin/env python3
"""Build the public course site into dist/ (or --out DIR).

  dist/index.html                    all courses
  dist/<course>/index.html           the course page: its workshops in order
  dist/<course>/<workshop>/...       a copy of courses/<course>/workshops/<workshop>/site/
  dist/server/cloud-init.yaml        the server setup, for download
  dist/feedback/static/              the feedback script and styles for the workshop pages

In copied HTML files, <pre ... data-include="path/from/repo/root"></pre> is filled with
that file's text (HTML-escaped). That is how the setup page shows the cloud-init without
keeping a second copy of it.

A workshop of kind "instructor" is copied like the others, but not listed on the course
page and without the feedback script: the instructor finds it by its address.

Every other workshop page also gets the feedback script (feedback/static/, served at
/feedback/static/) and a hash of the page, so feedback says which version someone saw.

Standard library only (Python 3.11+). Used by the Dockerfile and by scripts/check.py.
"""
import argparse
import hashlib
import html
import re
import shutil
import sys
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SITE_LANG = "nl"
LABELS = {
    "nl": {"self-study": "Zelfstudie", "live": "Workshop", "courses": "Cursussen",
           "course": "Cursus", "all": "Alle cursussen", "site": "Cursusmateriaal", "outcomes": "Wat je bereikt"},
    "en": {"self-study": "Self-study", "live": "Workshop", "courses": "Courses",
           "course": "Course", "all": "All courses", "site": "Course material", "outcomes": "What you achieve"},
}
# A small green check on a soft disc.
CHECK = ('<svg class="check" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="12"/>'
         '<path d="M7.4 12.4l3 3 6.2-6.3"/></svg>')
INCLUDE = re.compile(r'<pre([^>]*?)\sdata-include="([^"]+)"([^>]*)>.*?</pre>', re.S)


def load_toml(path):
    with path.open("rb") as f:
        return tomllib.load(f)


def courses():
    """[(slug, course, [(slug, workshop)])] in a stable order."""
    out = []
    for d in sorted((REPO / "courses").iterdir()):
        if not (d / "course.toml").is_file():
            continue
        course = load_toml(d / "course.toml")
        workshops = [(w, load_toml(d / "workshops" / w / "workshop.toml")) for w in course.get("workshops", [])]
        out.append((d.name, course, workshops))
    return out


def fill_includes(text, source):
    def repl(m):
        rel = m.group(2)
        path = (REPO / rel).resolve()
        if REPO not in path.parents or not path.is_file():
            sys.exit(f"build: {source}: data-include '{rel}' is not a file in the repository")
        return f'<pre{m.group(1)} data-include="{rel}"{m.group(3)}>{html.escape(path.read_text(encoding="utf-8"))}</pre>'
    return INCLUDE.sub(repl, text)


def add_feedback(text, kind, source):
    """Load the feedback script on a workshop page (feedback/README.md). ?v= changes with
    the files, so browsers fetch them again after an update."""
    version = hashlib.sha256(text.encode()).hexdigest()[:10]
    static = REPO / "feedback" / "static"
    v = hashlib.sha256(b"".join((static / f).read_bytes() for f in ("feedback.js", "feedback.css"))).hexdigest()[:8]
    tags = (f'<meta name="feedback-version" content="{version}">\n'
            f'<meta name="feedback-kind" content="{html.escape(kind)}">\n'
            f'<link rel="stylesheet" href="/feedback/static/feedback.css?v={v}">\n'
            f'<script src="/feedback/static/feedback.js?v={v}" defer></script>\n')
    if "</head>" not in text:
        sys.exit(f"build: {source}: no </head> to add the feedback script to")
    return text.replace("</head>", tags + "</head>", 1)


def page(lang, title, eyebrow, lead, items, back=None, outcomes=None):
    esc = html.escape
    goals = ""
    if outcomes:
        heading, entries = outcomes
        lis = []
        for i, o in enumerate(entries):
            text = f"<span>{esc(o['text'])}</span>" if o.get("text") else ""
            lis.append(f'<li style="--i:{i}">{CHECK}<span><b>{esc(o.get("title", ""))}</b>{text}</span></li>')
        lis = "\n".join(lis)
        goals = (f'<section class="outcomes" aria-labelledby="outcomes-h"><h2 id="outcomes-h">{esc(heading)}</h2>'
                 f'<ul>\n{lis}\n</ul></section>')
    rows = []
    for i, (href, t, meta, s, *rest) in enumerate(items, 1):
        meta_html = f'<span class="meta">{meta}</span>' if meta else ""
        cls = ' class="hl"' if rest and rest[0] else ""
        rows.append(
            f'<li{cls}><a href="{esc(href)}"><span class="num">{i}</span><span class="txt">'
            f'<span class="title">{esc(t)}</span>{meta_html}<span class="sum">{esc(s)}</span></span></a></li>')
    rows = "\n".join(rows)
    nav = f'<a class="back" href="{esc(back[0])}">← {esc(back[1])}</a>' if back else ""
    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap">
<style>
:root{{--bg:#fafafa;--panel:#fff;--fg:#171717;--muted:#666;--line:#e5e5e5;--blue:#2563eb;--ochre:#c2410c;--green:#16a34a;--green-soft:#e3f4e8;
  --display:"JetBrains Mono",ui-monospace,Menlo,monospace;--body:"Inter","Helvetica Neue",Arial,sans-serif}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#0a0a0a;--panel:#141414;--fg:#ededed;--muted:#a1a1a1;--line:#2a2a2a;--blue:#7aa2ff;--ochre:#fb923c;--green:#4ade80;--green-soft:#15291c;color-scheme:dark}}}}
:root[data-theme="dark"]{{--bg:#0a0a0a;--panel:#141414;--fg:#ededed;--muted:#a1a1a1;--line:#2a2a2a;--blue:#7aa2ff;--ochre:#fb923c;--green:#4ade80;--green-soft:#15291c;color-scheme:dark}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--fg);font:16px/1.65 var(--body);-webkit-font-smoothing:antialiased;padding:0 16px 4rem}}
.wrap{{max-width:760px;margin:0 auto}}
header{{padding:3.5rem 0 2rem;display:flex;flex-direction:column;gap:1rem}}
.eyebrow{{font-size:.75rem;font-weight:500;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}}
h1{{font-family:var(--display);font-weight:500;font-size:clamp(2rem,6vw,3rem);letter-spacing:-.04em;line-height:1.15;margin:0;text-wrap:balance}}
.lead{{font-size:1.15rem;color:var(--muted);margin:0;max-width:640px}}
.back{{color:var(--muted);text-decoration:none;font-size:.9rem}}
.back:hover{{color:var(--blue)}}
ol{{list-style:none;margin:0;padding:0;border-top:1px solid var(--line)}}
ol a{{display:grid;grid-template-columns:3rem 1fr;gap:1rem;padding:1.3rem 0;border-bottom:1px solid var(--line);text-decoration:none;color:var(--fg)}}
.num{{font-family:var(--display);font-size:1.6rem;font-weight:500;line-height:1.2}}
.txt{{display:flex;flex-direction:column;gap:.3rem;min-width:0}}
.title{{font-family:var(--display);font-size:1.3rem;font-weight:500;letter-spacing:-.02em;line-height:1.3}}
ol a:hover .title{{color:var(--blue)}}
.meta{{font-size:.88rem;color:var(--muted)}}
.chip{{font-family:var(--display);font-size:.75rem;border:1px solid var(--line);background:var(--panel);border-radius:4px;padding:0 .4rem;margin-right:.5rem}}
.chip.live{{border-color:var(--ochre);color:var(--ochre)}}
.sum{{color:var(--fg)}}
a:focus-visible{{outline:2px solid var(--blue);outline-offset:2px}}
.outcomes{{margin:.2rem 0 2.6rem}}
.outcomes h2{{margin:0 0 .9rem;font:500 .75rem var(--body);letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}}
.outcomes ul{{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,290px),1fr));gap:.9rem 2rem}}
.outcomes li{{display:grid;grid-template-columns:18px 1fr;gap:.7rem;align-items:start}}
.outcomes li > span{{display:flex;flex-direction:column;min-width:0}}
.outcomes b{{font-weight:600;font-size:.98rem;line-height:1.45}}
.outcomes li span span{{color:var(--muted);font-size:.92rem;line-height:1.5}}
.check{{width:18px;height:18px;margin-top:.2rem}}
.check circle{{fill:var(--green-soft)}}
.check path{{fill:none;stroke:var(--green);stroke-width:2.6;stroke-linecap:round;stroke-linejoin:round}}
ol:has(> li.hl:first-child){{border-top:0}}
li.hl a{{margin:0 0 .6rem;padding:1.4rem 1.4rem 1.5rem 1.1rem;border:2px solid var(--blue);border-radius:14px;background:var(--panel)}}
li.hl .num{{color:var(--blue)}}
li.hl .title{{font-size:1.45rem}}
</style>
</head>
<body>
<div class="wrap">
<header>{nav}<span class="eyebrow">{esc(eyebrow)}</span><h1>{esc(title)}</h1>{f'<p class="lead">{esc(lead)}</p>' if lead else ""}</header>
{goals}
<ol>
{rows}
</ol>
</div>
</body>
</html>
"""


def build(out):
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    all_courses = courses()
    site_labels = LABELS[SITE_LANG]
    course_items = []
    for slug, course, workshops in all_courses:
        lang = course.get("language", SITE_LANG)
        lab = LABELS.get(lang, LABELS["en"])
        items = []
        for w, ws in workshops:
            src = REPO / "courses" / slug / "workshops" / w / "site"
            dst = out / slug / w
            shutil.copytree(src, dst)
            kind = ws.get("kind", "self-study")
            for f in dst.rglob("*.html"):
                rel = f.relative_to(out)
                text = fill_includes(f.read_text(encoding="utf-8"), rel)
                f.write_text(text if kind == "instructor" else add_feedback(text, kind, rel), encoding="utf-8")
            if kind == "instructor":    # published, but not on the course page
                continue
            meta = (f'<span class="chip{" live" if kind == "live" else ""}">{html.escape(lab.get(kind, kind))}</span>'
                    f'{html.escape(ws.get("duration", ""))}')
            items.append((f"{w}/", ws.get("title", w), meta, ws.get("summary", ""), ws.get("highlight") is True))
        (out / slug / "index.html").write_text(
            page(lang, course.get("title", slug), lab["course"], course.get("summary", ""), items,
                 back=("../", lab["all"]),
                 outcomes=(course.get("outcomes_heading", lab["outcomes"]), course.get("outcomes", []))),
            encoding="utf-8")
        course_items.append((f"{slug}/", course.get("title", slug), "", course.get("summary", "")))
    (out / "index.html").write_text(
        page(SITE_LANG, site_labels["courses"], site_labels["site"], "", course_items), encoding="utf-8")
    shutil.copytree(REPO / "feedback" / "static", out / "feedback" / "static")
    (out / "server").mkdir()
    shutil.copy2(REPO / "server" / "cloud-init.yaml", out / "server" / "cloud-init.yaml")
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--out", default=str(REPO / "dist"))
    out = build(p.parse_args().out)
    print(f"built {out}: {sum(1 for _ in out.rglob('*') if _.is_file())} files")


if __name__ == "__main__":
    main()
