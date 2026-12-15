"""Shows that Eval Arena works, one check per line. Exit code 0 means every check that ran passed.

python tools/see_it_run.py            # live check runs if Ollama answers on 127.0.0.1:11434
python tools/see_it_run.py --no-live  # skip the live model check (CI has no Ollama)
python tools/see_it_run.py --browser  # also open the page in Chromium with Playwright
"""
import argparse
import json
import pathlib
import sys
import tempfile
import threading
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from arena import graders, providers, report, run as runmod, server, site, votes  # noqa: E402
from arena.fake_api import FakeAPI  # noqa: E402
from oracle import oracle_replies  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-live", action="store_true")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--run", default="runs/local-4-models.jsonl")
    a = ap.parse_args()
    tasks = runmod.load_tasks(ROOT / "tasks" / "tasks.jsonl")
    by_id = {t["id"]: t for t in tasks}

    cats = sorted({t["category"] for t in tasks})
    check("40 tasks in 5 categories", len(tasks) == 40 and len(cats) == 5, ", ".join(cats))

    samples = [("math-02", "145", 1.0), ("math-02", "150", 0.0), ("label-03", "billing", 1.0),
               ("json-03", '{"date": "2027-03-04", "time": "15:30", "room": "B12"}', 1.0),
               ("code-05", "```python\ndef second_largest(n):\n    return sorted(set(n))[-2]\n```", 0.5),
               ("fmt-03", "Mars", 1.0), ("fmt-03", "Mars is a planet.", 0.0)]
    got = [graders.grade(by_id[i], text)[0] for i, text, _ in samples]
    check("graders give the expected score on 7 hand-made answers", got == [s for *_, s in samples], str(got))

    with tempfile.TemporaryDirectory() as d, FakeAPI(oracle_replies()) as fake:
        models = [providers.ModelConfig("anthropic-sdk", "anthropic", "standin", base_url=fake.url),
                  providers.ModelConfig("openai-sdk", "openai", "standin", base_url=fake.url + "/v1")]
        rows = runmod.run(models, tasks, f"{d}/r.jsonl", log=lambda *x: None, warmup=False)
        n_anth = sum(1 for r in fake.requests if r[0] == "/v1/messages")
        n_oai = sum(1 for r in fake.requests if r[0] == "/v1/chat/completions")
        check("both SDK providers stream all 40 answers from the stand-in server, every grade 1.0",
              all(r["score"] == 1.0 for r in rows) and len(rows) == 80,
              f"{n_anth} Anthropic Messages calls, {n_oai} OpenAI Chat Completions calls")

    if not a.no_live:
        models, _ = providers.load_config(ROOT / "arena.toml")
        try:
            urllib.request.urlopen(models[0].base_url.rsplit("/v1", 1)[0] + "/api/tags", timeout=3)
            live = True
        except OSError:
            live = False
            print("SKIP  live models: Ollama does not answer at", models[0].base_url)
        if live:
            for cfg in models:
                r = providers.make(cfg).complete(runmod.SYSTEM, by_id["label-02"]["prompt"], max_tokens=40)
                check(f"live: {cfg.name} answers through the OpenAI SDK", bool(r.text.strip()) and r.output_tokens > 0,
                      f"{r.text.strip()[:40]!r}, {r.output_tokens} tokens, {r.seconds:.2f} s")

    run_path = ROOT / a.run
    rows = runmod.load_rows(run_path)
    data = json.loads((ROOT / "docs" / "data" / "run.json").read_text(encoding="utf-8"))
    table, _ = report.leaderboard(rows)
    check("page data matches the recorded run", data["leaderboard"] == json.loads(json.dumps(table)),
          f"{len(rows)} answers from {len(table)} models in {a.run}")
    n_models = len(table)
    check("page has one blind pair for every two models on every task",
          len(data["pairs"]) == len(votes.make_pairs(rows)) == 40 * n_models * (n_models - 1) // 2,
          f"{len(data['pairs'])} pairs")
    regraded = sum(abs(graders.grade(by_id[r["task"]], r["text"])[0] - r["score"]) < 1e-4 for r in rows if not r["error"])
    check("re-grading the recorded answers gives the recorded grades", regraded == sum(1 for r in rows if not r["error"]),
          f"{regraded} answers")

    with tempfile.TemporaryDirectory() as d:
        srv = server.make_server(docs=ROOT / "docs", votes_path=f"{d}/votes.jsonl", port=0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        p = data["pairs"][0]
        req = urllib.request.Request(base + "/api/vote", json.dumps({"pair": p["id"], "winner": "b"}).encode())
        reply = json.load(urllib.request.urlopen(req))
        back = json.load(urllib.request.urlopen(base + "/api/votes"))
        check("vote server stores a vote and returns the Elo table", reply["ok"] and len(back["votes"]) == 1
              and back["elo"][0]["model"] == p["b"], f"winner {p['b']}")
        if a.browser:
            browser_checks(base, p)
        srv.shutdown()

    print(f"\n{sum(results)} of {len(results)} checks passed")
    sys.exit(0 if all(results) else 1)


def browser_checks(base, first_pair):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page(viewport={"width": 1280, "height": 800})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html")
        page.wait_for_selector("body[data-ready='1']")
        shown_a, shown_b = page.text_content("#atext"), page.text_content("#btext")
        check("page shows the first blind pair, answers in the recorded A and B order",
              (shown_a, shown_b) == (first_pair["a_text"], first_pair["b_text"]) and not page.text_content("#aname"),
              f"{len(shown_a)} and {len(shown_b)} characters, model names hidden")
        page.keyboard.press("1")
        page.wait_for_function("document.getElementById('aname').textContent.length > 0")
        check("voting with key 1 reveals the two model names", bool(page.inner_text("#aname")),
              page.inner_text("#aname") + " / " + page.inner_text("#bname"))
        page.goto(base + "/index.html#board")
        page.wait_for_selector("#elo td")
        rows = page.locator("#auto tr").count() - 1
        check("leaderboard tab lists every model and the stored vote", rows >= 2 and "1 votes" in page.inner_text("#elonote"),
              f"{rows} models")
        check("no script errors in the page", not errors, "; ".join(errors))
        b.close()


if __name__ == "__main__":
    main()
