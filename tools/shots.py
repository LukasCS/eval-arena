"""Takes the screenshots in shots/ (1280x800) from the real page, served by the real vote server.

python tools/shots.py      # after `python -m arena site runs/local-4-models.jsonl`
"""
import pathlib
import sys
import tempfile
import threading

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from arena import server  # noqa: E402

OUT = ROOT / "shots"


def main():
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        srv = server.make_server(docs=ROOT / "docs", votes_path=f"{d}/votes.jsonl", port=0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_address[1]}/index.html"
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 800})

            def ready(url):
                page.goto("about:blank")
                page.goto(url)
                page.wait_for_selector("body[data-ready='1']")
                page.wait_for_timeout(200)

            ready(base)
            # skip ahead to the first pair on a code task, so both answers hold code
            for _ in range(60):
                if page.inner_text("#vcat") == "code":
                    break
                page.click("#skip")
            page.screenshot(path=OUT / "eval-arena-1.png")
            page.keyboard.press("1")
            page.wait_for_function("document.getElementById('aname').textContent.length > 0")
            page.screenshot(path=OUT / "eval-arena-2.png")
            page.wait_for_timeout(1300)
            page.evaluate("localStorage.clear()")  # the leaderboard shot shows no votes: none were cast by a person
            ready(base + "#board")
            page.screenshot(path=OUT / "eval-arena-3.png")
            ready(base + "#answers=code-07")
            page.screenshot(path=OUT / "eval-arena-4.png")
            browser.close()
        srv.shutdown()
    for f in sorted(OUT.glob("*.png")):
        print(f.relative_to(ROOT))


if __name__ == "__main__":
    main()
