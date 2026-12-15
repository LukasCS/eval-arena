Eval Arena - the same tasks sent to several language models, graded automatically and voted on blind | Python, Anthropic SDK, OpenAI SDK, Ollama, CUDA GPU inference, JavaScript

- Built one provider interface over the Anthropic Messages and OpenAI Chat Completions SDKs with streaming, token counts and time to first token; 40 tasks on 4 local models through both SDKs gave identical grades on all 160 answers, with 0 failed calls.
- Ran the benchmark on a 4-core cloud CPU and on an RTX 5090 GPU: median answer time fell from 0.80-2.08 s to 0.11-0.12 s and throughput rose from 18-27 to 394-530 output tokens per second.
- Wrote automatic graders for math, labels, JSON extraction, code (run against tests in a sandboxed process with 5 s CPU and 512 MB memory limits on Linux and Windows) and format rules; re-grading all 160 answers takes 0.55 s.
- Made a blind pairwise vote with an Elo rating (240 pairs), served by a standard-library server or as a static page, checked end to end in Chromium (15 of 15 checks).

Skills it proves: LLM evaluation (automatic grading, blind pairwise comparison, Elo), the Anthropic and OpenAI Python SDKs (streaming, usage), local models with Ollama on GPU, Python, sandboxing (setrlimit, Windows job objects), JavaScript, Playwright end-to-end checks, GitHub Actions and Pages.
