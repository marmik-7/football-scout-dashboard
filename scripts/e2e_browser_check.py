import os
import sys
import threading
import time
from urllib.request import urlopen

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from app.app import app


def _wait_for_server(url, timeout=15.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urlopen(url, timeout=1.0) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.2)
    raise RuntimeError(f"Timed out waiting for Dash server at {url}")


def run_e2e_browser_check():
    server = make_server("127.0.0.1", 0, app.server, threaded=True)
    port = server.server_port
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{port}"

    console_errors = []
    page_errors = []

    try:
        _wait_for_server(base_url)

        with sync_playwright() as p:
            browser = None
            for launch_kwargs in ({"channel": "chrome"}, {"channel": "msedge"}, {}):
                try:
                    browser = p.chromium.launch(headless=True, **launch_kwargs)
                    break
                except Exception:
                    continue
            if browser is None:
                raise RuntimeError("No Chromium/Chrome/Edge executable available for Playwright.")
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()

            page.on(
                "console",
                lambda msg: console_errors.append(msg.text)
                if (msg.type == "error" and "ERR_NAME_NOT_RESOLVED" not in msg.text)
                else None,
            )
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            routes = [
                "/",
                "/player-explorer",
                "/player-profile",
                "/player-comparison",
                "/similar-players",
                "/playing-styles",
                "/player-rankings",
                "/shortlists",
            ]
            for route in routes:
                page.goto(base_url + route, wait_until="networkidle")
                page.wait_for_timeout(450)
                body_len = page.evaluate("document.body.innerText.trim().length")
                assert body_len > 80, f"Route {route} rendered unexpectedly empty body ({body_len} chars)"

            # 1. Command Palette Ctrl+K + ArrowDown + Enter navigation
            page.goto(base_url + "/", wait_until="networkidle")
            page.keyboard.press("Control+k")
            page.wait_for_selector("#cmd-palette-input", state="visible", timeout=5000)
            page.fill("#cmd-palette-input", "Florian Wirtz")
            page.wait_for_timeout(150)
            results_text = page.inner_text("#cmd-palette-results")
            assert "Florian Wirtz" in results_text
            page.keyboard.press("ArrowDown")
            page.keyboard.press("Enter")
            page.wait_for_timeout(600)
            assert "/player-profile" in page.url or "/player-explorer" in page.url

            # 1b. Home interactive Spotlight Switcher + Launchpad prompt navigation
            page.goto(base_url + "/", wait_until="networkidle")
            page.wait_for_timeout(400)
            page.locator("label", has_text="Finisher").click()
            page.wait_for_timeout(450)
            assert "CLINICAL FINISHER" in page.inner_text(".tl-spotlight--broadcast").upper()
            page.locator("span.tl-prompt-pill", has_text="U23 Midfielders").click()
            page.wait_for_timeout(600)
            assert "/player-explorer" in page.url and "pos=MF" in page.url

            # 2. Player Profile URL sync + rich selector hydration + portrait lightbox + Pitch Zone Map
            page.goto(base_url + "/player-profile?player=Bukayo%20Saka", wait_until="networkidle")
            page.wait_for_timeout(600)
            assert page.locator(".tl-pitch-map").count() == 1
            assert page.locator(".tl-pitch-zone__cell").count() == 5
            page.locator("button.tl-hero-stage-btn").click()
            page.wait_for_selector("#profile-portrait-modal-body img", state="visible", timeout=5000)
            page.keyboard.press("Escape")
            page.wait_for_timeout(200)
            page.locator("label", has_text="7D Radar").click()
            page.wait_for_timeout(300)
            assert "chart=radar" in page.url, f"Expected chart=radar in URL, got {page.url}"

            # 3. Explorer pagination reset + clickable Matrix sort headers + Cards Compare Queue Dock
            page.goto(base_url + "/player-explorer", wait_until="networkidle")
            page.wait_for_timeout(600)
            page.locator("label", has_text="Cards").click()
            page.wait_for_timeout(500)
            queue_btns = page.locator("button.tl-queue-compare-btn")
            assert queue_btns.count() >= 2
            queue_btns.nth(0).click()
            page.wait_for_timeout(150)
            queue_btns.nth(1).click()
            page.wait_for_timeout(250)
            assert page.locator(".tl-compare-dock").count() == 1
            assert "Compare (2)" in page.inner_text(".tl-compare-dock")
            page.locator("a.tl-dock-cta").click()
            page.wait_for_selector(".tl-tape-strip", timeout=6000)

            page.goto(base_url + "/player-explorer", wait_until="networkidle")
            page.wait_for_timeout(600)
            page.locator("label", has_text="Full Matrix").click()
            page.wait_for_timeout(600)
            page.locator("button.scout-sort-header", has_text="CRE").click()
            page.wait_for_timeout(600)
            cre_text = page.locator("button.scout-sort-header", has_text="CRE").inner_text()
            assert "▼" in cre_text or "▲" in cre_text, f"Expected active sort arrow on CRE, got {cre_text}"

            # 3b. Shortlists 3-Column Board (Kanban) view
            page.goto(base_url + "/shortlists", wait_until="networkidle")
            page.wait_for_timeout(500)
            page.locator("label", has_text="Board").click()
            page.wait_for_timeout(450)
            assert page.locator(".tl-kanban-col").count() == 3

            # 4. Mobile 390px layout smoke check
            page.set_viewport_size({"width": 390, "height": 844})
            page.goto(base_url + "/player-comparison?players=Erling%20Haaland|Kylian%20Mbapp%C3%A9|Florian%20Wirtz", wait_until="networkidle")
            page.wait_for_timeout(600)
            overflow_px = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            assert overflow_px <= 2, f"Unexpected horizontal page overflow on 390px mobile: {overflow_px}px"

            browser.close()

        assert not console_errors, f"Console errors detected: {console_errors}"
        assert not page_errors, f"Uncaught page errors detected: {page_errors}"
        print("PASS: Headless Chromium E2E check across all 8 routes, Spotlight, Pitch Map, Compare Dock, Board, Ctrl+K, URL sync, Explorer sort, and 390px layout!")
    finally:
        server.shutdown()


if __name__ == "__main__":
    run_e2e_browser_check()
