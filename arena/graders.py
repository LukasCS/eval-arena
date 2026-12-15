"""Automatic grading. Every grader takes the task and the model's text and returns (score 0..1, note).

Kinds:
- number: the last number in the reply must equal `answer`.
- label: the reply, lowercased and stripped of punctuation, must contain exactly one of `labels`, and it must be `answer`.
- json: the first {...} object in the reply must parse and hold every key of `answer` with the same value
  (strings compared case-insensitively). Score is the share of keys that match.
- code: the first Python code block is run with `tests` appended, in a separate process with a time limit and
  a memory limit. Score is the share of `assert` lines that pass.
- checks: a list of small rules on the text (line count, words, must contain, must not contain, regex).
  Score is the share of rules that hold.
"""
import json
import re
import subprocess
import sys
import tempfile

NUMBER = re.compile(r"-?\d[\d,]*(?:\.\d+)?")


def _numbers(text):
    out = []
    for m in NUMBER.findall(text):
        try:
            out.append(float(m.replace(",", "")))
        except ValueError:
            pass
    return out


def grade_number(task, text):
    nums = _numbers(text)
    if not nums:
        return 0.0, "no number in the reply"
    got = nums[-1]
    ok = abs(got - float(task["answer"])) < 1e-6
    return (1.0 if ok else 0.0), f"last number {got:g}, expected {task['answer']}"


def grade_label(task, text):
    words = set(re.sub(r"[^a-z\s-]", " ", text.lower()).split())
    found = [lab for lab in task["labels"] if lab in words]
    if len(found) != 1:
        return 0.0, f"labels found: {found or 'none'}"
    return (1.0 if found[0] == task["answer"] else 0.0), f"said {found[0]}, expected {task['answer']}"


def first_json_object(text):
    start = text.find("{")
    while start != -1:
        depth = 0
        in_str = False
        esc = False
        for i in range(start, len(text)):
            c = text[i]
            if in_str:
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == '"':
                    in_str = False
            elif c == '"':
                in_str = True
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[start:i + 1])
                    except json.JSONDecodeError:
                        break
        start = text.find("{", start + 1)
    return None


def _same(a, b):
    if isinstance(a, str) and isinstance(b, str):
        return a.strip().lower() == b.strip().lower()
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return abs(a - b) < 1e-6
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def grade_json(task, text):
    obj = first_json_object(text)
    if not isinstance(obj, dict):
        return 0.0, "no JSON object in the reply"
    want = task["answer"]
    good = [k for k in want if k in obj and _same(obj[k], want[k])]
    bad = [k for k in want if k not in good]
    return len(good) / len(want), ("all keys match" if not bad else f"wrong or missing: {', '.join(bad)}")


CODE_BLOCK = re.compile(r"```(?:python|py)?[ \t]*\n(.*?)```", re.S)

RUNNER = r'''
import sys
MEMORY, CPU_SECONDS = 512 * 1024 * 1024, 5
if sys.platform == "win32":
    # Windows has no setrlimit: put this process in a job object with the same two limits.
    import ctypes
    from ctypes import wintypes
    class BASIC(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]
    class IO(ctypes.Structure):
        _fields_ = [(n, ctypes.c_uint64) for n in ("r", "w", "o", "rb", "wb", "ob")]
    class EXTENDED(ctypes.Structure):
        _fields_ = [("Basic", BASIC), ("Io", IO), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t)]
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateJobObjectW.restype = wintypes.HANDLE
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    job = k32.CreateJobObjectW(None, None)
    info = EXTENDED()
    info.Basic.LimitFlags = 0x100 | 0x2 | 0x2000  # process memory, process time, kill on job close
    info.Basic.PerProcessUserTimeLimit = CPU_SECONDS * 10_000_000  # in 100 ns units
    info.ProcessMemoryLimit = MEMORY
    if not (job and k32.SetInformationJobObject(wintypes.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info))
            and k32.AssignProcessToJobObject(wintypes.HANDLE(job), wintypes.HANDLE(k32.GetCurrentProcess()))):
        print("LOAD", "NoSandbox")
        sys.exit(0)
else:
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
ns = {}
src = open(sys.argv[1], encoding="utf-8").read()
tests = open(sys.argv[2], encoding="utf-8").read().splitlines()
try:
    exec(compile(src, "answer.py", "exec"), ns)
except BaseException as e:
    print("LOAD", type(e).__name__)
    sys.exit(0)
for line in tests:
    if not line.strip():
        continue
    try:
        exec(line, ns)
        print("PASS")
    except BaseException as e:
        print("FAIL", type(e).__name__)
'''


def extract_code(text):
    blocks = CODE_BLOCK.findall(text)
    if blocks:
        return max(blocks, key=len)
    return text if "def " in text else None


def grade_code(task, text, timeout=10):
    code = extract_code(text)
    if code is None:
        return 0.0, "no code in the reply"
    tests = task["tests"]
    with tempfile.TemporaryDirectory() as d:
        src, tst, run = f"{d}/answer.py", f"{d}/tests.txt", f"{d}/runner.py"
        open(src, "w", encoding="utf-8").write(code)
        open(tst, "w", encoding="utf-8").write("\n".join(tests))
        open(run, "w", encoding="utf-8").write(RUNNER)
        try:
            p = subprocess.run([sys.executable, "-I", run, src, tst], cwd=d, capture_output=True, text=True,
                               timeout=timeout, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return 0.0, f"timed out after {timeout} s"
    lines = p.stdout.split()
    if lines[:1] == ["LOAD"]:
        return 0.0, f"code did not load ({lines[1] if len(lines) > 1 else 'error'})"
    passed = p.stdout.count("PASS")
    return passed / len(tests), f"{passed} of {len(tests)} tests pass"


def _check(rule, text):
    kind, value = rule
    lines = [ln for ln in text.strip().splitlines() if ln.strip()]
    if kind == "lines":
        return len(lines) == value
    if kind == "max_words":
        return len(text.split()) <= value
    if kind == "contains":
        return value.lower() in text.lower()
    if kind == "not_contains":
        return value.lower() not in text.lower()
    if kind == "every_line_starts":
        return bool(lines) and all(ln.lstrip().startswith(value) for ln in lines)
    if kind == "regex":
        return re.search(value, text, re.M) is not None
    if kind == "upper":
        letters = [c for c in text if c.isalpha()]
        return bool(letters) and all(c.isupper() for c in letters)
    raise ValueError(f"unknown check {kind}")


def grade_checks(task, text):
    results = [(_check(r, text), r) for r in task["checks"]]
    failed = [f"{k}={v}" for ok, (k, v) in results if not ok]
    return sum(ok for ok, _ in results) / len(results), ("all rules hold" if not failed else
                                                          "failed: " + "; ".join(failed))


GRADERS = {"number": grade_number, "label": grade_label, "json": grade_json, "code": grade_code,
           "checks": grade_checks}


def strip_thinking(text):
    """Some small models write <think>...</think> before the answer; grade only what comes after."""
    return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()


def grade(task, text):
    return GRADERS[task["grader"]](task, strip_thinking(text))
