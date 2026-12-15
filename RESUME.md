Eval Arena - the same tasks sent to several language models, graded automatically and voted on blind | Python, Anthropic SDK, OpenAI SDK, Ollama, JavaScript

- Built one provider interface over the Anthropic and OpenAI SDKs with streaming, token counts and time to first token, and ran 40 tasks on 4 local models in Ollama: 160 answers, 0 failed calls, scores from 0.35 to 0.71.
- Wrote automatic graders for math, labels, JSON extraction, code (run against tests in a separate process with CPU and memory limits) and format rules; re-grading all 160 answers takes 0.55 s.
- Made a blind pairwise vote with an Elo rating (240 pairs), served by a standard-library server or as a static page, checked end to end in Chromium (15 of 15 checks).

Skills it proves: LLM evaluation (automatic grading, blind pairwise comparison, Elo), the Anthropic and OpenAI Python SDKs (streaming, usage), local models with Ollama, Python, JavaScript, Playwright end-to-end checks, GitHub Actions and Pages.
