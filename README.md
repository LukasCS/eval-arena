# Eval Arena

The same task goes to several language models. Each answer is graded automatically, timed and counted in
tokens, and a person can vote on pairs of answers without seeing which model wrote them. One provider layer
talks to models through the **Anthropic SDK** (Messages API) and the **OpenAI SDK** (Chat Completions API).

**Paid APIs were not called.** Four free models ran in [Ollama](https://github.com/ollama/ollama): first on a
4-core cloud CPU (Ollama 0.13.5, OpenAI SDK), then on an RTX 5090 laptop (Ollama 0.40.18) through **both** SDKs:
the OpenAI SDK against Ollama's OpenAI-compatible endpoint and the Anthropic SDK against its Anthropic-compatible
Messages endpoint. Both SDKs gave the same grade for every one of the 160 answers. To use a paid model, change
`base_url`, the model id and the key in `arena.toml`; the code stays the same.

**See it:** https://lukascs.github.io/eval-arena/ (a recorded replay of the cloud run: blind vote, leaderboard
and every answer)

![A blind pair on a code task: two answers, no model names, four vote buttons](shots/eval-arena-1.png)

## What it does

- **One small interface for every model.** `Provider.complete(system, prompt)` returns the text, input and
  output tokens, the whole time and the time to the first token. `AnthropicProvider` streams with
  `client.messages.stream`; `OpenAIProvider` streams with `client.chat.completions.create(stream=True,
  stream_options={"include_usage": True})`. The base URL is always passed, so an `ANTHROPIC_BASE_URL` in the
  environment can never send the calls somewhere else.
- **40 original tasks, graded by code.** Five kinds, eight tasks each:
  - math: the last number in the reply must be the answer;
  - classify: exactly one label from a fixed set;
  - extract: a JSON object whose keys are compared one by one (partial credit);
  - code: a Python function, run with `assert` tests in a separate process with a 5 s CPU limit and a 512 MB
    memory limit (partial credit per test);
  - format: small rules on the text (line count, word limit, capitals, must contain, regex).
- **Speed and cost.** Each answer records seconds, seconds to the first token, output tokens per second and
  cost = tokens × the prices in `arena.toml` (0 for local models).
- **Blind vote.** Every two models on every task make one pair (240 pairs for 4 models). A and B are shuffled
  with a fixed seed. Names show only after the vote. Votes become an Elo rating (K = 24, start 1000, a tie or
  "both bad" is half a win each), the same rule in Python (`arena/votes.py`) and in the page.
- **Two ways to vote.** `python -m arena serve` serves the page and saves votes to `votes.jsonl`
  (standard library only). On the static page the votes stay in the browser and can be downloaded as JSON.

## Run it

```sh
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt

# the four models: GGUF files that Docker publishes on Docker Hub, checked by sha256, loaded into Ollama
docker run -d --name ollama -p 11434:11434 ollama/ollama:0.13.5
python tools/fetch_models.py models/ qwen3-0.6b=ai/qwen3:0.6B-Q4_K_M qwen2.5-0.5b=ai/qwen2.5:0.5B-F16 \
    granite4-350m=ai/granite-4.0-h-nano:350M-Q8_0 smollm2-360m=ai/smollm2:360M-Q4_K_M
sh tools/ollama_create.sh models/

python -m arena run --out runs/my-run.jsonl          # every task to every model in arena.toml
python -m arena report runs/my-run.jsonl              # the leaderboard
python -m arena site runs/my-run.jsonl                # writes docs/data/run.json for the page
python -m arena serve                                  # http://127.0.0.1:8020/ with votes saved on disk
python -m arena elo votes.jsonl                        # Elo from the saved votes
```

The chat templates for the four models are in `ollama/*.Modelfile`. Ollama 0.13.5 took no chat template from
three of these GGUF files (it did for smollm2), so each Modelfile writes the message format that the template
stored in the GGUF file describes. The Qwen3 template opens an
empty `<think></think>` block, which is how Qwen3 answers without a reasoning section.

## Measured

Recorded run `runs/local-4-models.jsonl`: 40 tasks × 4 models, `max_tokens` 512, temperature 0, in Ollama 0.13.5
on a cloud computer with 4 cores of an Intel Xeon at 2.10 GHz, no GPU, 15 December 2026. Command:
`python -m arena run --out runs/local-4-models.jsonl`, then `python tools/prove.py`.

| model | score | classify | code | extract | format | math | median s | first token s | tokens/s | out tokens | cost USD |
|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen3-0.6b | 0.71 | 0.50 | 0.73 | 0.58 | 0.88 | 0.88 | 2.08 | 0.37 | 21.9 | 1990 | 0.0000 |
| qwen2.5-0.5b | 0.57 | 0.63 | 0.42 | 0.65 | 0.67 | 0.50 | 1.89 | 0.25 | 18.4 | 3044 | 0.0000 |
| granite4-350m | 0.48 | 0.38 | 0.55 | 0.60 | 0.73 | 0.13 | 0.80 | 0.26 | 27.4 | 952 | 0.0000 |
| smollm2-360m | 0.35 | 0.50 | 0.31 | 0.38 | 0.46 | 0.13 | 1.65 | 0.19 | 25.3 | 2571 | 0.0000 |

- 0 of 160 calls failed; 65 of 160 answers got a full grade. The whole run took 448 s of model time and
  8,557 output tokens.
- qwen3-0.6b scored highest overall and in math (7 of 8), code and format; qwen2.5-0.5b scored highest in
  classify and extract.
- granite4-350m was the fastest per answer (median 0.80 s) because it wrote the shortest answers (952 tokens
  in all); qwen2.5-0.5b wrote the most (3,044).
- Re-grading all 160 answers takes 0.55 s; each of the 32 code answers runs in its own process in about 16 ms.
- The providers add a median of 3.3 ms (Anthropic SDK) and 4.1 ms (OpenAI SDK) per streamed call, measured
  against the stand-in server on the same computer.
- One grader was fixed after the run: the format task fmt-06 ("1. one" to "5. five") now ignores capital
  letters, because "1. One" follows the instruction. The grades were computed again from the recorded answers
  with `python -m arena regrade runs/local-4-models.jsonl` (4 grades changed); the answers were not re-run.
- Two things the grades show about the tasks: in the extract tasks, small models often wrapped the fields in a
  `"keys"` object, which the grader counts as missing keys; in the code tasks, an answer whose own example
  `assert` lines fail when the code loads scores 0.

### The same 40 tasks on the laptop GPU, through both SDKs

Windows 11 laptop, NVIDIA RTX 5090 Laptop GPU (24 GB), Intel Core Ultra 9 275HX, Ollama 0.40.18, the same four
GGUF files (checked by sha256), `max_tokens` 512, temperature 0, 15 December 2026. Commands:
`python -m arena run --out runs/laptop-openai-sdk.jsonl` and
`python -m arena run --config arena-anthropic.toml --out runs/laptop-anthropic-sdk.jsonl`, then
`python -m arena report` on each.

| model | score | classify | code | extract | format | math | median s | first token s | tokens/s (OpenAI SDK / Anthropic SDK) |
|---|---|---|---|---|---|---|---|---|---|
| qwen3-0.6b | 0.68 | 0.50 | 0.71 | 0.58 | 0.83 | 0.75 | 0.12 | 0.05 | 441.8 / 460.1 |
| qwen2.5-0.5b | 0.52 | 0.50 | 0.65 | 0.44 | 0.88 | 0.13 | 0.11 | 0.04 | 393.8 / 395.0 |
| granite4-350m | 0.50 | 0.25 | 0.79 | 0.58 | 0.73 | 0.13 | 0.12 | 0.08 | 404.6 / 455.6 |
| smollm2-360m | 0.39 | 0.50 | 0.37 | 0.50 | 0.56 | 0.00 | 0.11 | 0.05 | 528.2 / 529.8 |

- **The two SDKs agree.** Every grade and every output-token count is the same through the Anthropic SDK and
  the OpenAI SDK (all 160 answers), so the provider layer adds nothing of its own to the answers.
- **About 20 times faster on the GPU.** Median time per answer 0.11 to 0.12 s against 0.80 to 2.08 s on the
  cloud CPU; 394 to 530 output tokens per second against 18 to 27.
- **The grades moved between the two machines** (qwen2.5-0.5b 0.57 to 0.52, smollm2-360m 0.35 to 0.39): same
  files and temperature 0, but a newer Ollama and a GPU instead of a CPU, so the greedy answers are not
  identical. The ranking of the top model did not change.
- Ollama 0.40 switches on Qwen3's thinking by itself, which left the visible answer empty; `reasoning_effort =
  "none"` (OpenAI SDK) and `thinking = { type = "disabled" }` (Anthropic SDK) in the config keep the answer in
  the reply.

**Blind-vote ratings: not run yet.** They need a person to vote; the page and the server are ready.

## Checks

```sh
python -m pytest -q                              # 19 tests
python tools/see_it_run.py --browser             # 15 checks with Ollama running, 11 without (--no-live)
python tools/prove.py                            # every number in "Measured"
python tools/shots.py                            # the screenshots in shots/
```

- `pytest`: 19 passed. They include a whole run of all 40 tasks through **both** SDKs against the stand-in
  server with hand-written correct answers (every grade 1.0), a failed call, a missing key, the base URL not
  taken from the environment, the code time limit, Elo, the blind pairs and the vote server.
- `see_it_run.py --browser` (in the Playwright 1.66.0 Docker image, Chromium): 11 of 11 checks, without Ollama.
  With Ollama running, `see_it_run.py` adds one live answer from each of the four models: 4 of 4 passed.
- On the laptop (Windows 11, Python 3.13.15): `pytest` 19 passed; `see_it_run.py --browser` 15 of 15 with the
  four models live in Ollama 0.40.18.
- CI (`.github/workflows/check.yml`, actions pinned by commit SHA) runs the tests and the checks without
  Ollama and publishes `docs/` to GitHub Pages.

## Tested with

- Linux cloud machine: Python 3.13 (tests, the run, prove.py) and Python 3.12 (the Playwright image:
  see_it_run.py, shots.py), anthropic 2.21.0, openai 3.69.1, Ollama 0.13.5, Playwright 1.66.0 with Chromium.
- Windows 11 laptop: Python 3.13.15, the same packages, Ollama 0.40.18 on an RTX 5090. Running here found two
  Linux-only spots, both fixed: the code sandbox used `resource.setrlimit`, which Windows lacks, so every code
  answer scored 0 (it now puts the runner in a Windows job object with the same 5 s CPU and 512 MB memory
  limits); and files were written without an encoding, which stopped a run at the first non-Latin-1 character
  (all files are UTF-8 now).

**Not run yet:** macOS, any paid API.

## The models

| name | Docker Hub | size | licence (from the image) |
|---|---|---|---|
| qwen3-0.6b | ai/qwen3:0.6B-Q4_K_M | 484 MB | Apache 2.0 |
| qwen2.5-0.5b | ai/qwen2.5:0.5B-F16 | 994 MB | Apache 2.0 |
| granite4-350m | ai/granite-4.0-h-nano:350M-Q8_0 | 366 MB | Apache 2.0 |
| smollm2-360m | ai/smollm2:360M-Q4_K_M | 271 MB | Apache 2.0 |

## Files

- `arena/providers.py`: the interface, the two SDK providers, the config loader.
- `arena/graders.py`: the five graders. `tasks/tasks.jsonl` is written by `tools/make_tasks.py`.
- `arena/run.py`, `arena/report.py`, `arena/votes.py`, `arena/site.py`, `arena/server.py`: run, leaderboard,
  pairs and Elo, page data, vote server. `python -m arena` is the command line.
- `arena/fake_api.py`: the stand-in server for both API formats, used by the tests and the checks.
- `docs/`: the static page and the recorded run as `docs/data/run.json`.
- `runs/local-4-models.jsonl`: every answer of the recorded run, with its grade and timing.

## Licence

MIT. The tasks were written for this repository.
