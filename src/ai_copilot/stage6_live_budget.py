"""One-process, fail-closed spending ledger for an Owner-authorized Stage 6 local trial.

Every limit comes from the specific Owner authorization passed by the caller;
nothing is inherited from an earlier authorization. The Count endpoint is free
per OpenAI Support's token-counting guidance checked 2026-12-01. The request
explicitly selects Standard service tier. This is not the production P5 ledger
and grants no production dispatch authority.
"""
from __future__ import annotations

from decimal import Decimal


PER_GENERATION_RESERVE = Decimal("0.01")
MAX_REQUESTS_PER_AUTHORIZATION = 6  # Largest Stage 6 tranche ever proposed (3 cases x 2 turns).
MAX_USD_LIMIT = Decimal("1.00")     # Guard against a mistyped ceiling; real ceilings are cents.
MAX_INPUT_TOKENS_PER_GENERATION = 8_000
MAX_OUTPUT_TOKENS_PER_GENERATION = 2_500
STANDARD_INPUT = Decimal("0.10") / Decimal(1_000_000)
STANDARD_CACHED_INPUT = Decimal("0.01") / Decimal(1_000_000)
STANDARD_OUTPUT = Decimal("0.50") / Decimal(1_000_000)


class Stage6BudgetRejected(RuntimeError):
    pass


def _authorized_count(value: object) -> int:
    if type(value) is not int or not 1 <= value <= MAX_REQUESTS_PER_AUTHORIZATION:
        raise Stage6BudgetRejected("AUTHORIZATION_LIMIT_INVALID")
    return value


class Stage6LiveBudget:
    """Serial reservation; a reservation remains charged even after a failure."""

    def __init__(self, *, max_count_requests: int, max_generation_requests: int,
                 limit_usd: Decimal) -> None:
        self.max_count_requests = _authorized_count(max_count_requests)
        self.max_generation_requests = _authorized_count(max_generation_requests)
        if (type(limit_usd) is not Decimal or not limit_usd.is_finite()
                or not PER_GENERATION_RESERVE <= limit_usd <= MAX_USD_LIMIT):
            raise Stage6BudgetRejected("AUTHORIZATION_LIMIT_INVALID")
        self.limit_usd = limit_usd
        self.count_requests = 0
        self.generation_requests = 0
        self.reserved_usd = Decimal(0)
        self.estimated_actual_usd = Decimal(0)
        self.uncertain = False

    def before_count(self) -> None:
        if self.uncertain or self.count_requests >= self.max_count_requests:
            raise Stage6BudgetRejected("COUNT_ALLOWANCE_EXHAUSTED_OR_UNCERTAIN")
        # OpenAI Support states POST /v1/responses/input_tokens is free.
        self.count_requests += 1

    def before_generation(self, counted_input_tokens: int) -> None:
        if (self.uncertain or self.generation_requests >= self.max_generation_requests
                or type(counted_input_tokens) is not int
                or not 0 < counted_input_tokens <= MAX_INPUT_TOKENS_PER_GENERATION
                or self.reserved_usd + PER_GENERATION_RESERVE > self.limit_usd):
            raise Stage6BudgetRejected("GENERATION_BUDGET_OR_LIMIT_REJECTED")
        # USD 0.01 covers the full 8k/2.5k cap even at higher cache-write and
        # Fast/regional token rates; the request itself is pinned to Standard.
        self.reserved_usd += PER_GENERATION_RESERVE
        self.generation_requests += 1

    def reconcile(self, *, input_tokens: int, output_tokens: int,
                  cached_input_tokens: int | None, service_tier: str) -> Decimal:
        if (self.uncertain or service_tier != "default"
                or type(input_tokens) is not int
                or not 0 < input_tokens <= MAX_INPUT_TOKENS_PER_GENERATION
                or type(output_tokens) is not int
                or not 0 < output_tokens <= MAX_OUTPUT_TOKENS_PER_GENERATION
                or type(cached_input_tokens) is not int
                or not 0 <= cached_input_tokens <= input_tokens):
            self.uncertain = True
            raise Stage6BudgetRejected("ACTUAL_USAGE_OR_TIER_UNCERTAIN")
        actual = ((input_tokens - cached_input_tokens) * STANDARD_INPUT
                  + cached_input_tokens * STANDARD_CACHED_INPUT
                  + output_tokens * STANDARD_OUTPUT)
        if actual > PER_GENERATION_RESERVE or self.estimated_actual_usd + actual > self.limit_usd:
            self.uncertain = True
            raise Stage6BudgetRejected("ACTUAL_COST_EXCEEDS_RESERVATION")
        self.estimated_actual_usd += actual
        return actual

    @property
    def remaining_reserved_budget(self) -> Decimal:
        return self.limit_usd - self.reserved_usd
