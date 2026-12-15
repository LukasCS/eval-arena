"""python -m arena run|report|regrade|site|serve|elo"""
import argparse
import json
import sys

from . import providers, report, run as runmod, server, site, votes


def main(argv=None):
    p = argparse.ArgumentParser(prog="arena", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="send every task to every model in the config")
    r.add_argument("--config", default="arena.toml")
    r.add_argument("--tasks", default="tasks/tasks.jsonl")
    r.add_argument("--out", required=True)
    r.add_argument("--only", nargs="*", help="model names from the config to run (default: all)")
    r.add_argument("--limit", type=int, help="first N tasks only")
    rep = sub.add_parser("report", help="print the leaderboard of a run file")
    rep.add_argument("run")
    rep.add_argument("--json", action="store_true")
    g = sub.add_parser("regrade", help="grade the recorded answers again with the current graders")
    g.add_argument("run")
    g.add_argument("--tasks", default="tasks/tasks.jsonl")
    s = sub.add_parser("site", help="write docs/data/run.json from a run file")
    s.add_argument("run")
    s.add_argument("--tasks", default="tasks/tasks.jsonl")
    s.add_argument("--note", default="")
    sv = sub.add_parser("serve", help="serve docs/ and record blind votes")
    sv.add_argument("--port", type=int, default=8020)
    sv.add_argument("--votes", default="votes.jsonl")
    e = sub.add_parser("elo", help="Elo ratings from a votes file")
    e.add_argument("votes")
    a = p.parse_args(argv)

    if a.cmd == "run":
        models, settings = providers.load_config(a.config)
        if a.only:
            models = [m for m in models if m.name in a.only]
            if not models:
                sys.exit("no model in the config matches --only")
        tasks = runmod.load_tasks(a.tasks)[: a.limit]
        rows = runmod.run(models, tasks, a.out, max_tokens=settings.get("max_tokens", 512))
        table, cats = report.leaderboard(rows)
        print(report.to_markdown(table, cats))
    elif a.cmd == "report":
        table, cats = report.leaderboard(runmod.load_rows(a.run))
        print(json.dumps(table, indent=1) if a.json else report.to_markdown(table, cats))
    elif a.cmd == "regrade":
        changed = runmod.regrade(a.run, runmod.load_tasks(a.tasks))
        for model, task, old, new in changed:
            print(f"{model:>22}  {task:<9} {old:.2f} -> {new:.2f}")
        print(f"{len(changed)} grades changed")
    elif a.cmd == "site":
        path, data = site.build(a.run, a.tasks, meta={"note": a.note, "run_file": a.run})
        print(f"wrote {path}: {len(data['results'])} answers, {len(data['pairs'])} pairs")
    elif a.cmd == "serve":
        server.serve(port=a.port, votes_path=a.votes)
    elif a.cmd == "elo":
        for e in votes.elo(votes.load_votes(a.votes)):
            print(f"{e['model']:>24}  {e['elo']:7.1f}  ({e['votes']} votes)")


if __name__ == "__main__":
    main()
