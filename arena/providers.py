"""One small interface in front of every model: `complete(system, prompt) -> Reply`.

Two implementations, one per SDK:

- `AnthropicProvider` calls the Messages API with the `anthropic` SDK (streaming, so the time to the first
  token is measured).
- `OpenAIProvider` calls the Chat Completions API with the `openai` SDK (streaming, usage in the last chunk).

Both take a `base_url`. In this repository they were run against local servers only: Ollama's
OpenAI-compatible /v1 endpoint, and a stand-in server (arena/fake_api.py) for the Anthropic format. Pointing
the same code at the paid APIs is a change of base_url, model id and API key in arena.toml; that was not done
here, so no paid API was called.
"""
import os
import time
from dataclasses import dataclass, field


ANTHROPIC_URL = "https://api.anthropic.com"
OPENAI_URL = "https://api.openai.com/v1"


@dataclass
class Reply:
    text: str
    input_tokens: int
    output_tokens: int
    seconds: float  # whole call
    first_token_seconds: float | None  # time to the first piece of text
    error: str | None = None


@dataclass
class ModelConfig:
    name: str  # the name shown in the arena
    provider: str  # "anthropic" or "openai"
    model: str  # the model id sent to the API
    base_url: str | None = None
    api_key_env: str | None = None  # name of the environment variable holding the key
    price_in: float = 0.0  # US dollars per million input tokens
    price_out: float = 0.0  # US dollars per million output tokens
    extra: dict = field(default_factory=dict)

    def cost(self, input_tokens, output_tokens):
        return (input_tokens * self.price_in + output_tokens * self.price_out) / 1_000_000


class Provider:
    def __init__(self, cfg: ModelConfig):
        self.cfg = cfg

    def api_key(self):
        if self.cfg.api_key_env:
            key = os.environ.get(self.cfg.api_key_env)
            if not key:
                raise RuntimeError(f"{self.cfg.name}: environment variable {self.cfg.api_key_env} is not set")
            return key
        return "local"  # Ollama ignores the key, the SDKs insist on one

    def options(self):
        """Extra request fields from arena.toml (for example temperature = 0), sent as they are."""
        return dict(self.cfg.extra)

    def complete(self, system, prompt, max_tokens=512) -> Reply:
        raise NotImplementedError


class AnthropicProvider(Provider):
    def __init__(self, cfg):
        super().__init__(cfg)
        import anthropic

        # the base URL is always passed, so an ANTHROPIC_BASE_URL in the environment never redirects the calls
        self.client = anthropic.Anthropic(api_key=self.api_key(), base_url=cfg.base_url or ANTHROPIC_URL,
                                          max_retries=1, timeout=600)

    def complete(self, system, prompt, max_tokens=512):
        start = time.perf_counter()
        first = None
        parts = []
        # SDK 2.x has no temperature argument; any extra field from the config goes in extra_body
        with self.client.messages.stream(model=self.cfg.model, max_tokens=max_tokens, system=system,
                                         messages=[{"role": "user", "content": prompt}],
                                         extra_body=self.options() or None) as stream:
            for text in stream.text_stream:
                if first is None and text:
                    first = time.perf_counter() - start
                parts.append(text)
            final = stream.get_final_message()
        return Reply("".join(parts), final.usage.input_tokens, final.usage.output_tokens,
                     time.perf_counter() - start, first)


class OpenAIProvider(Provider):
    def __init__(self, cfg):
        super().__init__(cfg)
        import openai

        self.client = openai.OpenAI(api_key=self.api_key(), base_url=cfg.base_url or OPENAI_URL, max_retries=1,
                                    timeout=600)

    def complete(self, system, prompt, max_tokens=512):
        start = time.perf_counter()
        first = None
        parts = []
        usage = None
        stream = self.client.chat.completions.create(
            model=self.cfg.model, max_tokens=max_tokens, stream=True, extra_body=self.options() or None,
            stream_options={"include_usage": True},
            messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}])
        for chunk in stream:
            if chunk.usage:
                usage = chunk.usage
            for choice in chunk.choices:
                text = choice.delta.content or ""
                if first is None and text:
                    first = time.perf_counter() - start
                parts.append(text)
        return Reply("".join(parts), usage.prompt_tokens if usage else 0, usage.completion_tokens if usage else 0,
                     time.perf_counter() - start, first)


PROVIDERS = {"anthropic": AnthropicProvider, "openai": OpenAIProvider}


def make(cfg: ModelConfig) -> Provider:
    try:
        return PROVIDERS[cfg.provider](cfg)
    except KeyError:
        raise ValueError(f"{cfg.name}: unknown provider {cfg.provider!r} (anthropic or openai)") from None


def load_config(path="arena.toml"):
    import tomllib

    with open(path, "rb") as f:
        raw = tomllib.load(f)
    known = set(ModelConfig.__dataclass_fields__)
    models = []
    for name, m in raw.get("models", {}).items():
        extra = {k: v for k, v in m.items() if k not in known}
        models.append(ModelConfig(name=name, **{k: v for k, v in m.items() if k in known and k != "name"},
                                  extra=extra))
    return models, raw.get("arena", {})
