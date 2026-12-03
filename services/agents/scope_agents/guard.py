"""`GuardedModel`: every model call goes through the budget and the step limit (design 9.5
layers 2 and 3).

It wraps any Strands model. Before a turn it counts the step, reserves the worst case against
the monthly budget, and only then lets the request through; afterwards it settles to the usage
the provider reported. Raising here stops the Strands loop before any request is sent, so a
refused call costs nothing.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator, AsyncIterable
from dataclasses import dataclass
from typing import Any

from strands.models.model import Model

from .budget import Budget
from .models import Price, estimate_input_tokens


class StepLimitReached(RuntimeError):
    """The agent asked for more model turns than its definition allows."""


@dataclass
class Usage:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


class GuardedModel(Model):
    def __init__(
        self,
        inner: Model,
        *,
        budget: Budget,
        price: Price,
        max_tokens: int,
        max_steps: int,
    ):
        self.inner = inner
        self.budget = budget
        self.price = price
        self.max_tokens = max_tokens
        self.max_steps = max_steps
        self.usage = Usage()

    @property
    def config(self) -> dict[str, Any]:
        cfg = self.inner.get_config()
        return dict(cfg) if isinstance(cfg, dict) else {}

    def update_config(self, **model_config: Any) -> None:
        self.inner.update_config(**model_config)

    def get_config(self) -> Any:
        return self.inner.get_config()

    async def structured_output(
        self, output_model: Any, prompt: Any, system_prompt: str | None = None, **kwargs: Any
    ) -> AsyncGenerator[dict[str, Any]]:
        raise NotImplementedError("Scope agents validate output in code")
        yield {}  # pragma: no cover

    def worst_case(self, messages: Any, system_prompt: str | None, tool_specs: Any) -> float:
        est = estimate_input_tokens(messages, system_prompt, tool_specs)
        return self.price.cost(est, self.max_tokens)

    async def stream(
        self,
        messages: Any,
        tool_specs: list | None = None,
        system_prompt: str | None = None,
        **kwargs: Any,
    ) -> AsyncIterable[dict[str, Any]]:
        if self.usage.calls >= self.max_steps:
            raise StepLimitReached(f"stopped after {self.max_steps} model turns")
        reservation = self.budget.reserve(self.worst_case(messages, system_prompt, tool_specs))
        self.usage.calls += 1
        reported: dict[str, int] | None = None
        try:
            async for event in self.inner.stream(messages, tool_specs, system_prompt, **kwargs):
                if "metadata" in event:
                    reported = event["metadata"].get("usage")
                yield event
        except BaseException:
            if reported is None:
                self.budget.release(reservation)
            raise
        if reported is None:
            # No usage reported: keep the whole reservation as spent, the safe side.
            self.budget.settle(reservation, reservation.micro / 1_000_000)
            return
        cost = self.price.cost(reported.get("inputTokens", 0), reported.get("outputTokens", 0))
        self.usage.input_tokens += reported.get("inputTokens", 0)
        self.usage.output_tokens += reported.get("outputTokens", 0)
        self.usage.cost_usd += cost
        self.budget.settle(reservation, cost)


def stopped_by_guard(exc: BaseException) -> BaseException | None:
    """The budget or step-limit stop behind an exception, if any. Strands wraps errors raised in
    later loop cycles in `EventLoopException`, so the cause chain is searched."""
    from .budget import BudgetExhausted

    seen: BaseException | None = exc
    while seen is not None:
        if isinstance(seen, BudgetExhausted | StepLimitReached):
            return seen
        seen = seen.__cause__ or seen.__context__
    return None


def root_cause(exc: BaseException) -> BaseException:
    """The first error behind Strands' wrappers, for the run's reason and the log."""
    seen = exc
    while (nxt := seen.__cause__ or seen.__context__) is not None:
        seen = nxt
    return seen
