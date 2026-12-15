"""Send every task to every model and write one JSON line per (task, model)."""
import json
import time

from . import graders, providers

SYSTEM = "You are a careful assistant. Follow the instructions in the user's message exactly."


def load_tasks(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def run(models, tasks, out_path, max_tokens=512, log=print, warmup=True):
    rows = []
    with open(out_path, "w", encoding="utf-8") as out:
        for cfg in models:
            prov = providers.make(cfg)
            if warmup:  # one short untimed call, so loading a local model is not counted in the first answer
                try:
                    prov.complete(SYSTEM, "Reply with OK.", max_tokens=4)
                except Exception:
                    pass
            for task in tasks:
                try:
                    r = prov.complete(SYSTEM, task["prompt"], max_tokens=max_tokens)
                except Exception as e:  # a failed call is recorded, not fatal
                    r = providers.Reply("", 0, 0, 0.0, None, error=f"{type(e).__name__}: {e}"[:300])
                score, note = graders.grade(task, r.text) if not r.error else (0.0, "call failed")
                gen_seconds = r.seconds - (r.first_token_seconds or 0)
                row = {
                    "task": task["id"], "category": task["category"], "model": cfg.name,
                    "provider": cfg.provider, "model_id": cfg.model, "text": r.text,
                    "input_tokens": r.input_tokens, "output_tokens": r.output_tokens,
                    "seconds": round(r.seconds, 4),
                    "first_token_seconds": None if r.first_token_seconds is None else round(r.first_token_seconds, 4),
                    "tokens_per_second": round(r.output_tokens / gen_seconds, 2) if gen_seconds > 0 and r.output_tokens > 1 else None,
                    "cost_usd": cfg.cost(r.input_tokens, r.output_tokens),
                    "score": round(score, 4), "grade_note": note, "error": r.error,
                    "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                }
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                out.flush()
                rows.append(row)
                log(f"{cfg.name:>22}  {task['id']:<9} score {score:.2f}  {r.seconds:6.2f} s  {note}")
    return rows


def load_rows(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def regrade(path, tasks):
    """Grade the recorded answers again with the current graders and rewrite the file. Returns changed rows."""
    by_id = {t["id"]: t for t in tasks}
    rows = load_rows(path)
    changed = []
    for r in rows:
        if r["error"]:
            continue
        score, note = graders.grade(by_id[r["task"]], r["text"])
        if round(score, 4) != r["score"] or note != r["grade_note"]:
            changed.append((r["model"], r["task"], r["score"], round(score, 4)))
            r["score"], r["grade_note"] = round(score, 4), note
    with open(path, "w", encoding="utf-8") as out:
        out.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    return changed
