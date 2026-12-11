"""Headless check of the portfolio page against the Harvard CV sync (11 Dec 2026).

Usage: python -m http.server 8765 --bind 127.0.0.1  (from the repo root), then
       python scripts/check-site.py [screenshot_dir]
"""
import re, sys
from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:8765/index.html"
SUMMARY = ("Full-stack Software Engineer delivering web and mobile apps from database schema and REST APIs "
           "to user interfaces with TypeScript, Laravel, Angular, Ionic Angular, React, Node.js, and Flutter.")
ALLOWED_LIVE = {"https://siniaja.samz.my.id/", "https://snapshore.samz.my.id/"}
shots = sys.argv[1] if len(sys.argv) > 1 else None
fails = []

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, channel="chrome")
    page = b.new_page(viewport={"width": 1400, "height": 1000})
    page.goto(URL, wait_until="networkidle")
    text = page.inner_text("body")

    if SUMMARY not in re.sub(r"\s+", " ", text):
        fails.append("about text is not the CV summary")
    for bad in ["25%", "70%", "8 customers", "100% data transparency", "by 40%", "habit.samz"]:
        if bad in text:
            fails.append(f"stale claim on page: {bad}")
    counts = page.eval_on_selector_all(".resume-lines__list", "ls => ls.map(l => l.children.length)")
    if counts[:3] != [7, 2, 1]:
        fails.append(f"experience bullet counts {counts[:3]} != [7, 2, 1]")

    # project links: every href on the page and in each popup
    hrefs = set(page.eval_on_selector_all("a[href]", "as => as.map(a => a.href)"))
    cards = page.eval_on_selector_all("[data-work-open]", "bs => [...new Set(bs.map(b => b.dataset.workOpen))]")
    if cards != ["siniaja", "snapshore", "habit-shaper"]:
        fails.append(f"cards {cards}")
    for slug in cards:
        page.locator(f'.work-card__cover[data-work-open="{slug}"]').click()
        page.wait_for_selector(".work-case__hero", state="visible")
        live = page.eval_on_selector_all(".work-case__visit", "as => as.map(a => a.href)")
        hrefs |= set(live)
        want = [] if slug == "habit-shaper" else [f"https://{slug}.samz.my.id/"]
        if live != want:
            fails.append(f"{slug} visit link {live} != {want}")
        if shots:
            page.wait_for_timeout(1500)  # popup fades in
            page.screenshot(path=f"{shots}/modal-{slug}.png")
        page.keyboard.press("Escape")
        page.wait_for_timeout(400)
    project = {h for h in hrefs if re.search(r"https?://[a-z-]+\.samz\.my\.id", h)}
    if not project <= ALLOWED_LIVE:
        fails.append(f"project links not allowed: {project - ALLOWED_LIVE}")

    if shots:
        page.locator("#resume").screenshot(path=f"{shots}/resume.png")
        page.locator("#about").screenshot(path=f"{shots}/about.png")
    b.close()

print("\n".join("FAIL: " + f for f in fails) or "OK: summary, experience, project links match the Harvard CV sync")
sys.exit(1 if fails else 0)
