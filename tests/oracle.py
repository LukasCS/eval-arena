"""Hand-written replies that pass every task. Used to check the whole pipeline end to end."""
import json
import pathlib

from arena import run as runmod

TASKS = runmod.load_tasks(pathlib.Path(__file__).resolve().parent.parent / "tasks" / "tasks.jsonl")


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
