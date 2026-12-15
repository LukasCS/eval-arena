"""A small local server: serves docs/ and stores blind votes in a JSON lines file.

POST /api/vote  {"pair": "<pair id>", "winner": "a"|"b"|"tie"|"both_bad"}
GET  /api/votes  -> {"votes": [...], "elo": [...]}
Only Python's standard library is used. It listens on 127.0.0.1 unless told otherwise.
"""
import json
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import votes as votemod

WINNERS = {"a", "b", "tie", "both_bad"}


class Handler(SimpleHTTPRequestHandler):
    pairs = {}
    votes_path = Path("votes.jsonl")
    lock = threading.Lock()

    def log_message(self, fmt, *args):
        pass

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/votes":
            vs = votemod.load_votes(self.votes_path)
            return self._json(200, {"votes": vs, "elo": votemod.elo(vs)})
        return super().do_GET()

    def do_POST(self):
        if self.path != "/api/vote":
            return self._json(404, {"error": "not found"})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n > 10_000:
                return self._json(413, {"error": "too large"})
            body = json.loads(self.rfile.read(n))
            pair = self.pairs[body["pair"]]
            if body["winner"] not in WINNERS:
                raise KeyError("winner")
        except (ValueError, KeyError, TypeError):
            return self._json(400, {"error": "need a known pair id and winner a, b, tie or both_bad"})
        vote = {"pair": pair["id"], "task": pair["task"], "a": pair["a"], "b": pair["b"], "winner": body["winner"],
                "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        with self.lock, open(self.votes_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(vote) + "\n")
        # the names are revealed only after the vote
        return self._json(200, {"ok": True, "a": pair["a"], "b": pair["b"]})


def make_server(docs="docs", votes_path="votes.jsonl", host="127.0.0.1", port=8020):
    data = json.loads((Path(docs) / "data" / "run.json").read_text(encoding="utf-8"))
    handler = type("BoundHandler", (Handler,), {"pairs": {p["id"]: p for p in data["pairs"]},
                                                 "votes_path": Path(votes_path)})
    return ThreadingHTTPServer((host, port), partial(handler, directory=str(docs)))


def serve(**kw):
    srv = make_server(**kw)
    print(f"Eval Arena on http://{srv.server_address[0]}:{srv.server_address[1]}/ (Ctrl+C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
