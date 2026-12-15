"""Leaderboard from a run file: score by category, speed, tokens and cost."""
import statistics
from decimal import ROUND_HALF_UP, Decimal
from collections import defaultdict


def leaderboard(rows):
    by_model = defaultdict(list)
    for r in rows:
        by_model[r["model"]].append(r)
    cats = sorted({r["category"] for r in rows})
    table = []
    for model, rs in by_model.items():
        ok = [r for r in rs if not r["error"]]
        tps = [r["tokens_per_second"] for r in ok if r["tokens_per_second"]]
        ttft = [r["first_token_seconds"] for r in ok if r["first_token_seconds"] is not None]
        entry = {
            "model": model, "tasks": len(rs), "errors": len(rs) - len(ok),
            "score": sum(r["score"] for r in rs) / len(rs),
            "by_category": {c: _mean([r["score"] for r in rs if r["category"] == c]) for c in cats},
            "median_seconds": statistics.median([r["seconds"] for r in ok]) if ok else None,
            "median_first_token_seconds": statistics.median(ttft) if ttft else None,
            "median_tokens_per_second": statistics.median(tps) if tps else None,
            "output_tokens": sum(r["output_tokens"] for r in rs),
            "input_tokens": sum(r["input_tokens"] for r in rs),
            "cost_usd": sum(r["cost_usd"] for r in rs),
        }
        table.append(entry)
    table.sort(key=lambda e: -e["score"])
    return table, cats


def _mean(xs):
    return sum(xs) / len(xs) if xs else None


def _f(x, fmt):
    """Rounds half up on the exact binary value, as JavaScript's toFixed does on the page."""
    if x is None:
        return "-"
    places = int(fmt.strip(".f"))
    return str(Decimal(x).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


def to_markdown(table, cats):
    head = ["model", "score"] + cats + ["median s", "first token s", "tokens/s", "out tokens", "cost USD"]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for e in table:
        cells = [e["model"], _f(e["score"], ".2f")] + [_f(e["by_category"][c], ".2f") for c in cats] + [
            _f(e["median_seconds"], ".2f"), _f(e["median_first_token_seconds"], ".2f"),
            _f(e["median_tokens_per_second"], ".1f"), str(e["output_tokens"]), _f(e["cost_usd"], ".4f")]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)
