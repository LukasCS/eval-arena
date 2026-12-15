"""Blind pairwise votes and an Elo rating built from them.

A pair is one task with the answers of two different models, shown as A and B in an order fixed by a seed,
so the voter does not know which model wrote which. A vote is "a", "b", "tie" or "both_bad".
"""
import itertools
import json
import random


def make_pairs(rows, seed=11):
    rng = random.Random(seed)
    by_task = {}
    for r in rows:
        if not r["error"]:
            by_task.setdefault(r["task"], []).append(r)
    pairs = []
    for task, rs in sorted(by_task.items()):
        for x, y in itertools.combinations(sorted(rs, key=lambda r: r["model"]), 2):
            if rng.random() < 0.5:
                x, y = y, x
            pairs.append({"id": f"{task}:{x['model']}|{y['model']}", "task": task, "a": x["model"], "b": y["model"],
                          "a_text": x["text"], "b_text": y["text"]})
    rng.shuffle(pairs)
    return pairs


def elo(votes, k=24, start=1000.0):
    """votes: dicts with a, b (model names) and winner in a, b, tie, both_bad. both_bad counts as a tie."""
    rating = {}
    counts = {}
    for v in votes:
        a, b = v["a"], v["b"]
        ra, rb = rating.setdefault(a, start), rating.setdefault(b, start)
        expected = 1 / (1 + 10 ** ((rb - ra) / 400))
        actual = {"a": 1.0, "b": 0.0}.get(v["winner"], 0.5)
        rating[a] = ra + k * (actual - expected)
        rating[b] = rb - k * (actual - expected)
        for m in (a, b):
            counts[m] = counts.get(m, 0) + 1
    return sorted(({"model": m, "elo": round(r, 1), "votes": counts[m]} for m, r in rating.items()),
                  key=lambda e: -e["elo"])


def load_votes(path):
    try:
        with open(path, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
    except FileNotFoundError:
        return []
