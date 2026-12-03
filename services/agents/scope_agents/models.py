"""Model tiers and model providers (build plan 5.1, design 9.5 layers 1 and 6).

Agents name a tier (`small` or `main`), never a model. The tier resolves through
`approved_models.json`, which is also what the CDK stack reads to write the IAM allowlist, so
code and permissions cannot disagree. Any model id outside that file is refused here before a
request is built, and refused again by IAM if this check were ever bypassed.

Providers:

- `none`: models are off; every agent runs its rule logic. The default for a deployment until
  the owner enables Bedrock model access and sets a budget.
- `bedrock`: Amazon Bedrock through Strands' `BedrockModel`. The only one that costs money.
- `ollama`: a free local model for development (needs `pip install ollama` and a running Ollama).
- `recorded`: `RecordedModel`, replies written in advance. Every test uses it, so the suite
  makes no Bedrock calls (layer 6).
"""

from __future__ import annotations

import json
import math
from collections.abc import AsyncGenerator, AsyncIterable, Iterable
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from strands.models.model import Model

Tier = Literal["small", "main"]
Provider = Literal["none", "bedrock", "ollama", "recorded"]
APPROVED_FILE = Path(__file__).with_name("approved_models.json")


class ModelNotApproved(ValueError):
    """A model id that is not on the approved list (design 9.5, layer 1)."""


@dataclass(frozen=True)
class Price:
    input_per_million: float
    output_per_million: float

    def cost(self, input_tokens: int, output_tokens: int) -> float:
        return (
            input_tokens * self.input_per_million + output_tokens * self.output_per_million
        ) / 1_000_000


@dataclass(frozen=True)
class Approved:
    region: str
    prices: dict[str, Price]
    foundation_models: dict[str, str]
    tiers: dict[str, tuple[str, int]]

    def price(self, model_id: str) -> Price:
        if model_id not in self.prices:
            raise ModelNotApproved(
                f"model {model_id!r} is not approved; use one of {sorted(self.prices)}"
            )
        return self.prices[model_id]


@cache
def approved(path: Path = APPROVED_FILE) -> Approved:
    raw = json.loads(Path(path).read_text())
    models = raw["models"]
    tiers = {name: (t["model"], int(t["max_tokens"])) for name, t in raw["tiers"].items()}
    for name, (model_id, _) in tiers.items():
        if model_id not in models:
            raise ModelNotApproved(f"tier {name} points at unapproved model {model_id}")
    return Approved(
        region=raw["region"],
        prices={
            m: Price(float(v["input_per_million"]), float(v["output_per_million"]))
            for m, v in models.items()
        },
        foundation_models={m: v["foundation_model"] for m, v in models.items()},
        tiers=tiers,
    )


class ModelSettings(BaseModel):
    """Deployment configuration for models. Tiers may be repointed at another approved model;
    nothing here can name a model outside the approved list."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: Provider = "recorded"
    small: str | None = None
    main: str | None = None
    max_tokens_small: int | None = Field(default=None, ge=16, le=4000)
    max_tokens_main: int | None = Field(default=None, ge=16, le=4000)
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"

    def resolve(self, tier: Tier) -> tuple[str, int]:
        """The model id and `max_tokens` for a tier, checked against the approved list."""
        a = approved()
        default_id, default_max = a.tiers[tier]
        model_id = (self.small if tier == "small" else self.main) or default_id
        cap = self.max_tokens_small if tier == "small" else self.max_tokens_main
        a.price(model_id)  # raises ModelNotApproved
        return model_id, cap or default_max


def build_model(settings: ModelSettings, tier: Tier, replies: Iterable[dict] = ()) -> Model:
    """The Strands model for a tier. Imports are local so the recorded provider needs no AWS
    client and the Lambda package does not load Ollama."""
    model_id, max_tokens = settings.resolve(tier)
    if settings.provider == "none":
        raise RuntimeError("models are off for this deployment")
    if settings.provider == "bedrock":
        from strands.models.bedrock import BedrockModel

        return BedrockModel(
            model_id=model_id,
            max_tokens=max_tokens,
            region_name=approved().region,
            temperature=0.2,
        )
    if settings.provider == "ollama":
        try:
            from strands.models.ollama import OllamaModel
        except ImportError as exc:  # pragma: no cover - depends on a local install
            raise RuntimeError(
                "local models need `uv pip install ollama` and Ollama running"
            ) from exc
        return OllamaModel(settings.ollama_host, model_id=settings.ollama_model)
    return RecordedModel(replies, model_id=model_id, max_tokens=max_tokens)


# ---------------------------------------------------------------- token estimate


def estimate_input_tokens(
    messages: Any, system_prompt: str | None = None, tool_specs: Any = None
) -> int:
    """A deliberately high estimate of a request's input tokens: one token per three
    characters of everything sent. Used only to reserve budget before a call; the reservation
    is settled to the provider's reported usage afterwards."""
    chars = len(json.dumps(messages, default=str))
    chars += len(system_prompt or "")
    chars += len(json.dumps(tool_specs or [], default=str))
    return math.ceil(chars / 3) + 16


# ---------------------------------------------------------------- recorded replies


class OutOfReplies(RuntimeError):
    """The test asked the model for more turns than were recorded."""


@dataclass
class RecordedCall:
    messages: list
    system_prompt: str | None
    tool_names: list[str]


class RecordedModel(Model):
    """A Strands model that plays back replies written in advance.

    Each reply is one model turn: `{"text": "..."}` or
    `{"tool": "name", "input": {...}}`, optionally with `"text"` before the tool call and
    `"usage": {"inputTokens": n, "outputTokens": m}`. Without `usage` the turn reports the
    estimated input and the reply's length, so budget tests see realistic numbers.
    """

    def __init__(
        self,
        replies: Iterable[dict],
        model_id: str = "recorded",
        max_tokens: int = 400,
    ):
        self.replies = list(replies)
        self.calls: list[RecordedCall] = []
        self.config: dict[str, Any] = {"model_id": model_id, "max_tokens": max_tokens}

    @classmethod
    def from_file(cls, path: Path, **kwargs: Any) -> RecordedModel:
        return cls(json.loads(Path(path).read_text()), **kwargs)

    def update_config(self, **model_config: Any) -> None:
        self.config.update(model_config)

    def get_config(self) -> dict[str, Any]:
        return dict(self.config)

    async def structured_output(
        self, output_model: Any, prompt: Any, system_prompt: str | None = None, **kwargs: Any
    ) -> AsyncGenerator[dict[str, Any]]:
        raise NotImplementedError("Scope agents validate output in code, not via the model")
        yield {}  # pragma: no cover

    async def stream(
        self,
        messages: Any,
        tool_specs: list | None = None,
        system_prompt: str | None = None,
        **kwargs: Any,
    ) -> AsyncIterable[dict[str, Any]]:
        names = [s.get("name", "") for s in (tool_specs or [])]
        self.calls.append(RecordedCall(list(messages), system_prompt, names))
        if not self.replies:
            raise OutOfReplies(f"no recorded reply for model turn {len(self.calls)}")
        reply = self.replies.pop(0)
        yield {"messageStart": {"role": "assistant"}}
        text = reply.get("text", "")
        if text:
            yield {"contentBlockDelta": {"delta": {"text": text}}}
            yield {"contentBlockStop": {}}
        stop = "end_turn"
        if "tool" in reply:
            n = len(self.calls)
            start = {"toolUse": {"toolUseId": f"rec-{n}", "name": reply["tool"]}}
            yield {"contentBlockStart": {"start": start}}
            delta = {"toolUse": {"input": json.dumps(reply.get("input", {}))}}
            yield {"contentBlockDelta": {"delta": delta}}
            yield {"contentBlockStop": {}}
            stop = "tool_use"
        yield {"messageStop": {"stopReason": stop}}
        usage = reply.get("usage") or {
            "inputTokens": estimate_input_tokens(messages, system_prompt, tool_specs) // 2,
            "outputTokens": max(1, len(text + json.dumps(reply.get("input", {}))) // 4),
        }
        usage = {**usage, "totalTokens": usage["inputTokens"] + usage["outputTokens"]}
        yield {"metadata": {"usage": usage, "metrics": {"latencyMs": 0}}}
