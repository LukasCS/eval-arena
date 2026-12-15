import json
import urllib.request

import pytest

from arena import graders, providers, report, run as runmod, server, site, votes
from arena.fake_api import FakeAPI

TASKS = runmod.load_tasks("tasks/tasks.jsonl")
BY_ID = {t["id"]: t for t in TASKS}


def test_tasks_file():
    assert len(TASKS) == 40
    assert len({t["id"] for t in TASKS}) == 40
    assert {t["category"] for t in TASKS} == {"math", "classify", "extract", "code", "format"}
    assert all(t["grader"] in graders.GRADERS for t in TASKS)


@pytest.mark.parametrize("text,score", [("So 9 bags.\n9", 1.0), ("50/6 = 8.33, so 8", 0.0), ("no idea", 0.0),
                                        ("<think>maybe 8</think>\nThe answer is 9.", 1.0)])
def test_number(text, score):
    assert graders.grade(BY_ID["math-01"], text)[0] == score


def test_number_with_comma():
    assert graders.grade({"grader": "number", "answer": 3400}, "Total: 3,400")[0] == 1.0


def test_label():
    t = BY_ID["label-01"]
    assert graders.grade(t, "Mixed.")[0] == 1.0
    assert graders.grade(t, "positive")[0] == 0.0
    assert graders.grade(t, "positive or mixed")[0] == 0.0  # two labels is not an answer


def test_json_partial_and_nested_braces():
    t = BY_ID["json-01"]
    assert graders.grade(t, 'Here: {"name": "ines rojo", "city": "Valparaiso", "age": 34}')[0] == 1.0
    assert graders.grade(t, '{"name": "Ines Rojo", "city": "Santiago", "age": "34"}')[0] == pytest.approx(1 / 3)
    assert graders.grade(t, "no json")[0] == 0.0
    assert graders.first_json_object('x {"a": "}"} y') == {"a": "}"}


def test_code_runs_tests_in_a_subprocess():
    t = BY_ID["code-03"]
    good = "```python\ndef chunk(items, size):\n    return [items[i:i+size] for i in range(0, len(items), size)]\n```"
    assert graders.grade(t, good) == (1.0, "3 of 3 tests pass")
    half = "```python\ndef chunk(items, size):\n    return [items]\n```"
    assert graders.grade(t, half)[0] == pytest.approx(1 / 3)
    assert graders.grade(t, "```python\ndef chunk(:\n```")[1].startswith("code did not load")


def test_code_time_limit():
    t = {"grader": "code", "tests": ["assert f() == 1"]}
    score, note = graders.grade_code(t, "```python\ndef f():\n    while True: pass\n```", timeout=20)
    assert score == 0.0  # stopped by the CPU limit or the timeout


def test_checks():
    t = BY_ID["fmt-01"]
    assert graders.grade(t, "- hold paper\n- reset a phone\n- make a hook")[0] == 1.0
    assert graders.grade(t, "1. a\n2. b")[0] == 0.0
    assert graders.grade(BY_ID["fmt-07"], "It turns source code into machine code. DONE")[0] == 1.0


def oracle_replies():
    """Replies that pass every task, written by hand to check the whole pipeline."""
    good = {
        "math": lambda t: str(t["answer"]), "classify": lambda t: t["answer"],
        "extract": lambda t: json.dumps(t["answer"]),
    }
    code = {
        "code-01": "def is_palindrome(s):\n    s = s.replace(' ', '').lower()\n    return s == s[::-1]",
        "code-02": "def fizz(n):\n    return ['FizzBuzz' if i % 15 == 0 else 'Fizz' if i % 3 == 0 else 'Buzz' if i % 5 == 0 else str(i) for i in range(1, n + 1)]",
        "code-03": "def chunk(items, size):\n    return [items[i:i+size] for i in range(0, len(items), size)]",
        "code-04": "def word_count(text):\n    d = {}\n    for w in text.split():\n        w = w.strip('.,!?').lower()\n        if w:\n            d[w] = d.get(w, 0) + 1\n    return d",
        "code-05": "def second_largest(nums):\n    u = sorted(set(nums))\n    return u[-2] if len(u) > 1 else None",
        "code-06": "def roman(n):\n    out = ''\n    for v, s in [(1000,'M'),(900,'CM'),(500,'D'),(400,'CD'),(100,'C'),(90,'XC'),(50,'L'),(40,'XL'),(10,'X'),(9,'IX'),(5,'V'),(4,'IV'),(1,'I')]:\n        while n >= v:\n            out += s\n            n -= v\n    return out",
        "code-07": "def merge_ranges(ranges):\n    out = []\n    for a, b in sorted(ranges):\n        if out and a <= out[-1][1]:\n            out[-1] = (out[-1][0], max(out[-1][1], b))\n        else:\n            out.append((a, b))\n    return out",
        "code-08": "def caesar(text, k):\n    r = ''\n    for c in text:\n        if c.isalpha():\n            base = ord('A') if c.isupper() else ord('a')\n            r += chr((ord(c) - base + k) % 26 + base)\n        else:\n            r += c\n    return r",
    }
    fmt = {"fmt-01": "- hold paper\n- reset a phone\n- make a hook", "fmt-02": "THE SEA IS WIDE AND COLD.",
           "fmt-03": "Mars", "fmt-04": "The rain comes down on every street\nand drums a song beneath my feet",
           "fmt-05": "The Last Lamp on the Cliff", "fmt-06": "1. one\n2. two\n3. three\n4. four\n5. five",
           "fmt-07": "A compiler turns source code into machine code. DONE", "fmt-08": "ana.soto@example.com"}
    out = {}
    for t in TASKS:
        if t["category"] == "code":
            out[t["prompt"]] = "```python\n" + code[t["id"]] + "\n```"
        elif t["category"] == "format":
            out[t["prompt"]] = fmt[t["id"]]
        else:
            out[t["prompt"]] = good[t["category"]](t)
    return out


def test_whole_run_through_both_sdks(tmp_path):
    with FakeAPI(oracle_replies()) as fake:
        models = [providers.ModelConfig("oracle-anthropic", "anthropic", "fake-1", base_url=fake.url,
                                        price_in=3, price_out=15),
                  providers.ModelConfig("oracle-openai", "openai", "fake-2", base_url=fake.url + "/v1"),
                  providers.ModelConfig("knows-nothing", "openai", "fake-3", base_url=fake.url + "/v1",
                                        extra={"temperature": 0})]
        rows = runmod.run(models[:2], TASKS, tmp_path / "run.jsonl", log=lambda *a: None)
        assert all(r["score"] == 1.0 for r in rows), [r for r in rows if r["score"] < 1]
        assert all(r["output_tokens"] > 0 and r["first_token_seconds"] is not None for r in rows)
        fake.replies = {}
        rows += runmod.run(models[2:], TASKS, tmp_path / "run2.jsonl", log=lambda *a: None)
        assert fake.requests[-1][2]["temperature"] == 0  # extra fields reach the request
        anth = [r for r in fake.requests if r[0] == "/v1/messages"]
        assert len(anth) == 40 and anth[0][2]["system"] == runmod.SYSTEM and anth[0][2]["stream"] is True
    table, cats = report.leaderboard(rows)
    assert [e["model"] for e in table][-1] == "knows-nothing"
    assert table[0]["score"] == 1.0 and table[-1]["score"] < 0.2
    oracle_a = next(e for e in table if e["model"] == "oracle-anthropic")
    assert oracle_a["cost_usd"] == pytest.approx(sum(r["cost_usd"] for r in rows if r["model"] == "oracle-anthropic"))
    assert oracle_a["cost_usd"] > 0
    assert "| model | score |" in report.to_markdown(table, cats)


def test_failed_call_is_recorded(tmp_path):
    cfg = providers.ModelConfig("down", "openai", "x", base_url="http://127.0.0.1:9/v1")
    rows = runmod.run([cfg], TASKS[:1], tmp_path / "r.jsonl", log=lambda *a: None)
    assert rows[0]["error"] and rows[0]["score"] == 0.0


def test_missing_key_is_a_clear_error(monkeypatch):
    monkeypatch.delenv("ARENA_TEST_KEY", raising=False)
    with pytest.raises(RuntimeError, match="ARENA_TEST_KEY"):
        providers.make(providers.ModelConfig("p", "openai", "x", api_key_env="ARENA_TEST_KEY"))


def test_base_url_never_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://example.invalid")
    p = providers.make(providers.ModelConfig("p", "anthropic", "x"))
    assert str(p.client.base_url).startswith("https://api.anthropic.com")


def test_config_file():
    models, settings = providers.load_config("arena.toml")
    assert models and all(m.provider in providers.PROVIDERS for m in models)
    assert all(m.base_url for m in models)  # every model in the shipped config points at a local server


def test_elo():
    vs = [{"a": "x", "b": "y", "winner": "a"}] * 10 + [{"a": "y", "b": "z", "winner": "tie"}]
    ranks = votes.elo(vs)
    assert ranks[0]["model"] == "x"
    assert next(e for e in ranks if e["model"] == "x")["votes"] == 10


def test_pairs_are_shuffled_and_complete(tmp_path):
    rows = [{"task": t, "model": m, "text": f"{t}-{m}", "error": None} for t in ("t1", "t2") for m in ("p", "q", "r")]
    pairs = votes.make_pairs(rows)
    assert len(pairs) == 6
    assert {p["a"] for p in pairs} != {"p"}  # A is not always the same model
    assert votes.make_pairs(rows) == pairs  # same seed, same order


def test_server_records_votes(tmp_path):
    rows = [{"task": "math-01", "category": "math", "model": m, "text": m, "score": 1.0, "grade_note": "",
             "seconds": 1.0, "first_token_seconds": 0.5, "tokens_per_second": 10.0, "output_tokens": 3,
             "input_tokens": 5, "cost_usd": 0.0, "error": None} for m in ("p", "q")]
    run = tmp_path / "run.jsonl"
    run.write_text("".join(json.dumps(r) + "\n" for r in rows))
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "index.html").write_text("ok")
    _, data = site.build(run, "tasks/tasks.jsonl", out_dir=docs / "data")
    srv = server.make_server(docs=docs, votes_path=tmp_path / "votes.jsonl", port=0)
    import threading
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        pair = data["pairs"][0]["id"]
        req = urllib.request.Request(base + "/api/vote", json.dumps({"pair": pair, "winner": "a"}).encode(),
                                     {"Content-Type": "application/json"})
        reply = json.load(urllib.request.urlopen(req))
        assert reply["ok"] and {reply["a"], reply["b"]} == {"p", "q"}
        bad = urllib.request.Request(base + "/api/vote", b'{"pair": "nope", "winner": "a"}')
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(bad)
        assert e.value.code == 400
        got = json.load(urllib.request.urlopen(base + "/api/votes"))
        assert len(got["votes"]) == 1 and got["elo"][0]["votes"] == 1
        assert urllib.request.urlopen(base + "/index.html").read() == b"ok"
    finally:
        srv.shutdown()
        srv.server_close()
