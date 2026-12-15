"""Prints every number the README states, from the recorded run and from timing the local pieces.

python tools/prove.py [runs/local-4-models.jsonl]
"""
import pathlib
import statistics
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from arena import graders, providers, report, run as runmod  # noqa: E402
from arena.fake_api import FakeAPI  # noqa: E402
from oracle import oracle_replies  # noqa: E402

run_path = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "runs/local-4-models.jsonl")
rows = runmod.load_rows(run_path)
table, cats = report.leaderboard(rows)
print(f"recorded run: {run_path.name}, {len(rows)} answers, {len({r['model'] for r in rows})} models, "
      f"{sum(1 for r in rows if r['error'])} failed calls")
print(report.to_markdown(table, cats))
total_s = sum(r["seconds"] for r in rows)
print(f"\ntotal model time: {total_s:.0f} s ({total_s / 60:.1f} min), output tokens {sum(r['output_tokens'] for r in rows)}")
full = sum(1 for r in rows if r["score"] == 1.0)
print(f"answers with a full grade: {full} of {len(rows)}")
for c in cats:
    best = max(table, key=lambda e: e["by_category"][c])
    print(f"best in {c}: {best['model']} {best['by_category'][c]:.2f}")

tasks = runmod.load_tasks(ROOT / "tasks" / "tasks.jsonl")
by_id = {t["id"]: t for t in tasks}
t0 = time.perf_counter()
for r in rows:
    graders.grade(by_id[r["task"]], r["text"])
g = time.perf_counter() - t0
code_rows = [r for r in rows if r["category"] == "code"]
t0 = time.perf_counter()
for r in code_rows:
    graders.grade(by_id[r["task"]], r["text"])
gc = time.perf_counter() - t0
print(f"\nre-grading all {len(rows)} answers: {g:.2f} s ({len(code_rows)} code answers run in a subprocess: "
      f"{gc / len(code_rows) * 1000:.0f} ms each)")

with tempfile.TemporaryDirectory() as d, FakeAPI(oracle_replies()) as fake:
    over = {}
    for prov, base in (("anthropic", fake.url), ("openai", fake.url + "/v1")):
        p = providers.make(providers.ModelConfig(prov, prov, "standin", base_url=base))
        times = []
        for t in tasks:
            t0 = time.perf_counter()
            p.complete(runmod.SYSTEM, t["prompt"])
            times.append(time.perf_counter() - t0)
        over[prov] = statistics.median(times) * 1000
    print(f"provider overhead against the stand-in server (median of 40 streamed calls): "
          f"Anthropic SDK {over['anthropic']:.1f} ms, OpenAI SDK {over['openai']:.1f} ms")
