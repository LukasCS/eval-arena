"""Writes docs/data/run.json for the static page from a run file."""
import json
import pathlib

from . import report, run as runmod, votes


def build(run_path, tasks_path, out_dir="docs/data", meta=None):
    rows = runmod.load_rows(run_path)
    tasks = {t["id"]: t for t in runmod.load_tasks(tasks_path)}
    table, cats = report.leaderboard(rows)
    data = {
        "meta": meta or {},
        "categories": cats,
        "leaderboard": table,
        "tasks": [{"id": t["id"], "category": t["category"], "prompt": t["prompt"], "grader": t["grader"]}
                  for t in tasks.values()],
        "results": [{k: r[k] for k in ("task", "model", "text", "score", "grade_note", "seconds",
                                       "first_token_seconds", "tokens_per_second", "output_tokens", "cost_usd",
                                       "error")} for r in rows],
        "pairs": votes.make_pairs(rows),
    }
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "run.json").write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    return out / "run.json", data
