#!/usr/bin/env python3
"""Open the built course pages in a headless browser and use them as a reader would.

  uv run --with playwright scripts/browser_test.py [--shots DIR]

Needs Playwright's chromium-headless-shell (python -m playwright install chromium-headless-shell).
On a machine without the browser's system libraries, point LD_LIBRARY_PATH and FONTCONFIG_FILE
at unpacked copies. Not part of scripts/check.py: that one runs everywhere without a browser.

Checks, for the prep, setup and instructor pages, in light and dark, wide and phone width:
no script errors, no horizontal scrolling; setup: IP and domain fill every command, the
cloud-init is on the page, the stepper reaches "Klaar"; instructor: ticks, the participant
sheet and the start time survive a reload, the clock times follow the start time, and the
course page does not list it.
"""
import argparse
import contextlib
import functools
import http.server
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_site  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

COURSE = "ai-coding-voor-onderzoek"
fails = []


def check(good, what):
    print(f"  {'ok  ' if good else 'FAIL'} {what}")
    if not good:
        fails.append(what)


@contextlib.contextmanager
def serve(root):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=str(root))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{srv.server_address[1]}"
    finally:
        srv.shutdown()


def new_page(browser, width, scheme, errors):
    ctx = browser.new_context(viewport={"width": width, "height": 900}, color_scheme=scheme)
    # No fonts from the network: the test must not depend on it.
    ctx.route("**/*", lambda r: r.abort() if "fonts.g" in r.request.url else r.continue_())
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "ERR_FAILED" not in m.text
            and "404" not in m.text else None)
    return ctx, page


def no_overflow(page, what):
    over = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    check(over <= 1, f"{what}: no horizontal scrolling ({over}px)")


def test_setup(browser, base, shots):
    print("setup page")
    errors = []
    ctx, page = new_page(browser, 1200, "light", errors)
    page.goto(f"{base}/{COURSE}/setup/")
    check("#cloud-config" in page.inner_text("pre.code.tall"), "the cloud-init is on the page")
    page.fill("#gegevens input[data-key=ip]", " 203.0.113.7 ")
    page.fill("#gegevens input[data-key=domain]", "https://www.Voorbeeld.nl/")
    check(page.inner_text("#stap5 pre.code") == "ssh dev@203.0.113.7", "the IP address fills the ssh command")
    check("https://hallo.voorbeeld.nl" in page.inner_text("#stap8 .prompt pre"), "the domain fills the first prompt, cleaned")
    left = page.evaluate("[...document.querySelectorAll('[data-fill]')].filter(s => /JOUW-IP|jouwdomein/.test(s.textContent)).length")
    check(left == 0, f"no placeholder left after filling in ({left})")
    page.reload()
    check(page.input_value("#stap3 input[data-key=ip]") == "203.0.113.7", "the values survive a reload")
    n = page.locator(".stepper .steps button").count()
    for _ in range(n):
        page.click(".stepper .next")
    check(page.locator(".stepper.complete").count() == 1, f"the diagram reaches 'Klaar' after {n} steps")
    check(page.locator("button.cp").count() >= 8, "copy buttons on the commands")
    check(not page.is_visible("#pi pre.code"), "the pi block in step 6 is closed at first")
    page.click("#pi summary")
    check(page.locator("#pi pre.code").first.inner_text() == "pi auth login openrouter --api-key" and page.is_visible("#pi pre.code"),
          "opened, it gives the command that stores the OpenRouter key")
    no_overflow(page, "wide")
    if shots:
        page.screenshot(path=str(shots / "setup-wide.png"), full_page=True)
    ctx.close()
    ctx, page = new_page(browser, 390, "dark", errors)
    page.goto(f"{base}/{COURSE}/setup/")
    no_overflow(page, "phone, dark")
    ctx.close()
    check(not errors, f"no script errors {errors[:2] if errors else ''}")


def test_prep(browser, base, shots):
    print("prep page")
    errors = []
    ctx, page = new_page(browser, 1200, "light", errors)
    page.goto(f"{base}/{COURSE}/prep/")
    check(page.inner_text(".intro .label").strip().lower() == "45 tot 60 minuten", "the page says 45 to 60 minutes")
    mins = sum(int(t.split()[0]) for t in page.locator(".toc .min").all_inner_texts() if t.strip())
    check(45 <= mins <= 60, f"the parts add up to that ({mins} min)")
    check(page.locator(".remember", has_text="user interface").count() == 1, "UI is explained as user interface where it is used")
    check(page.locator("dl.gloss dt", has_text="UI").count() >= 1, "UI is in the word list")
    step = page.locator(".assign > div", has_text="Claude Pro-abonnement")
    check(all(w in step.inner_text() for w in ("pi", "open source", "open weights", "OpenRouter", "EdenAI")),
          "the Claude step says pi with OpenRouter or EdenAI is the open alternative")
    if shots:
        step.screenshot(path=str(shots / "prep-claude-step.png"))
    no_overflow(page, "wide")
    page.goto(f"{base}/{COURSE}/")
    check("45 tot 60 minuten" in page.inner_text("body") and "pi" in page.inner_text(".outcomes"), "the course page: new duration, pi among the outcomes")
    ctx.close()
    ctx, page = new_page(browser, 390, "dark", errors)
    page.goto(f"{base}/{COURSE}/prep/")
    no_overflow(page, "phone, dark")
    ctx.close()
    check(not errors, f"no script errors {errors[:2] if errors else ''}")


def test_docent(browser, base, shots):
    print("instructor page")
    errors = []
    ctx, page = new_page(browser, 1200, "light", errors)
    page.goto(f"{base}/{COURSE}/docent/")
    check(page.locator("#sheet tbody tr").count() == 6, "six participant rows")
    page.check("input[data-todo=dryrun]")
    row = page.locator("#sheet tbody tr").first
    row.locator("input[type=text]").nth(0).fill("Test")
    row.locator("input[type=text]").nth(1).fill("203.0.113.7")
    row.locator("input[type=text]").nth(2).fill("https://www.voorbeeld.nl")
    hrefs = row.locator("td.links a").evaluate_all("a => a.map(x => x.href)")
    check(hrefs == ["https://hallo.voorbeeld.nl/", "http://203.0.113.7:8000/"], f"links to the app and to port 8000 ({hrefs})")
    for i in range(9):
        row.locator("input[type=checkbox]").nth(i).check()
    check("all" in (row.get_attribute("class") or ""), "a row with nine ticks is marked done")
    page.click("#addrow")
    check(page.locator("#sheet tbody tr").count() == 7, "a participant can be added")
    page.fill("#start", "13:00")
    times = page.locator(".plan td[data-min]").all_inner_texts()
    check(times[0] == "13:00" and times[-1] == "16:00" and "14:15" in times, f"clock times follow the start time ({times[0]} to {times[-1]})")
    page.reload()
    row = page.locator("#sheet tbody tr").first
    check(page.is_checked("input[data-todo=dryrun]"), "ticks survive a reload")
    check(row.locator("input[type=text]").nth(0).input_value() == "Test" and row.locator("input[type=checkbox]:checked").count() == 9
          and page.locator("#sheet tbody tr").count() == 7, "the sheet survives a reload")
    check(page.input_value("#start") == "13:00", "the start time survives a reload")
    page.once("dialog", lambda d: d.accept())
    page.click("#clearsheet")
    check(page.locator("#sheet tbody tr").count() == 6 and row.locator("input[type=text]").nth(0).input_value() == "", "the sheet can be emptied")
    check(page.locator("script[src*=feedback]").count() == 0, "no feedback script on the instructor page")
    check(page.locator("#pi dl.gloss > div").count() >= 5 and page.locator('.toc a[href="#pi"]').count() == 1, "a section on a participant with pi")
    no_overflow(page, "wide")
    if shots:
        page.screenshot(path=str(shots / "docent-wide.png"), full_page=True)
    ctx.close()
    for scheme in ("dark",):
        ctx, page = new_page(browser, 390, scheme, errors)
        page.goto(f"{base}/{COURSE}/docent/")
        no_overflow(page, f"phone, {scheme}")
        if shots:
            page.screenshot(path=str(shots / "docent-phone-dark.png"), full_page=True)
        ctx.close()
    ctx, page = new_page(browser, 1200, "light", errors)
    page.goto(f"{base}/{COURSE}/")
    check(page.locator('a[href="docent/"]').count() == 0 and page.locator('a[href="setup/"]').count() == 1,
          "the course page lists setup, not the instructor page")
    ctx.close()
    check(not errors, f"no script errors {errors[:2] if errors else ''}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--shots", type=Path, help="save full-page screenshots here")
    args = ap.parse_args()
    if args.shots:
        args.shots.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="courseware-site-") as tmp, serve(build_site.build(Path(tmp) / "dist")) as base, \
            sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        test_prep(browser, base, args.shots)
        test_setup(browser, base, args.shots)
        test_docent(browser, base, args.shots)
        browser.close()
    print(f"{'FAILED' if fails else 'ok'}: {len(fails)} failed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
