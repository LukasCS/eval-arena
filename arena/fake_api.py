"""A stand-in server that speaks the streaming formats of the Anthropic Messages API (POST /v1/messages) and the
OpenAI Chat Completions API (POST /v1/chat/completions). It answers from a dict {prompt: reply}, so the two
providers can be tested end to end through the real SDKs without a network or a key. It is a test tool, not a
model: it knows only the replies it is given.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class FakeAPI:
    def __init__(self, replies=None, default="I do not know.", chunk=7):
        self.replies = replies or {}
        self.default = default
        self.chunk = chunk
        self.requests = []  # (path, headers, body) of every call
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
                fake.requests.append((self.path, dict(self.headers), body))
                if self.path.endswith("/v1/messages"):
                    return fake._anthropic(self, body)
                if self.path.endswith("/chat/completions"):
                    return fake._openai(self, body)
                self.send_response(404)
                self.end_headers()

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}"

    def _answer(self, prompt):
        text = self.replies.get(prompt, self.default)
        pieces = [text[i:i + self.chunk] for i in range(0, len(text), self.chunk)] or [""]
        return text, pieces, max(1, len(prompt.split())), max(1, len(text.split()))

    @staticmethod
    def _start_sse(h):
        h.send_response(200)
        h.send_header("Content-Type", "text/event-stream")
        h.send_header("Cache-Control", "no-cache")
        h.end_headers()

    def _anthropic(self, h, body):
        prompt = body["messages"][-1]["content"]
        text, pieces, n_in, n_out = self._answer(prompt)
        self._start_sse(h)

        def ev(name, data):
            h.wfile.write(f"event: {name}\ndata: {json.dumps(data)}\n\n".encode())
            h.wfile.flush()

        ev("message_start", {"type": "message_start", "message": {
            "id": "msg_fake", "type": "message", "role": "assistant", "model": body["model"], "content": [],
            "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": n_in, "output_tokens": 1}}})
        ev("content_block_start", {"type": "content_block_start", "index": 0,
                                   "content_block": {"type": "text", "text": ""}})
        for p in pieces:
            ev("content_block_delta", {"type": "content_block_delta", "index": 0,
                                       "delta": {"type": "text_delta", "text": p}})
        ev("content_block_stop", {"type": "content_block_stop", "index": 0})
        ev("message_delta", {"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": None},
                             "usage": {"output_tokens": n_out}})
        ev("message_stop", {"type": "message_stop"})

    def _openai(self, h, body):
        prompt = body["messages"][-1]["content"]
        text, pieces, n_in, n_out = self._answer(prompt)
        self._start_sse(h)

        def chunk(choices, usage=None):
            d = {"id": "chatcmpl-fake", "object": "chat.completion.chunk", "created": 0, "model": body["model"],
                 "choices": choices}
            if usage:
                d["usage"] = usage
            h.wfile.write(f"data: {json.dumps(d)}\n\n".encode())
            h.wfile.flush()

        for i, p in enumerate(pieces):
            delta = {"content": p} | ({"role": "assistant"} if i == 0 else {})
            chunk([{"index": 0, "delta": delta, "finish_reason": None}])
        chunk([{"index": 0, "delta": {}, "finish_reason": "stop"}])
        if (body.get("stream_options") or {}).get("include_usage"):
            chunk([], {"prompt_tokens": n_in, "completion_tokens": n_out, "total_tokens": n_in + n_out})
        h.wfile.write(b"data: [DONE]\n\n")
