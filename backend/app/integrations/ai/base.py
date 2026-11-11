from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Protocol

from app.schemas.intent import ProposedPolicyDraft


class AIProviderError(Exception):
    """Base error for AI provider failures."""


class AIProviderUnavailableError(AIProviderError):
    """Raised when credentials are missing or the AI service cannot be reached."""


class AITimeoutError(AIProviderError):
    """Raised when an AI model request exceeds the configured timeout."""


class AIRateLimitError(AIProviderError):
    """Raised when the upstream AI provider returns rate-limit / 429."""


class AIResponseValidationError(AIProviderError):
    """Raised when an AI model returns malformed or schema-invalid output."""


@dataclass
class AgentTurnResult:
    proposed_items: list[dict[str, Any]]
    reasoning_summary: str
    tool_events: list[dict[str, Any]] = field(default_factory=list)
    execution_mode: str = "FIXTURE"
    provider_name: str = "fixture"
    model_name: str = "deterministic-fixture-v1"
    used_fallback: bool = False
    fallback_reason: str | None = None


@dataclass
class GeneratedAttackVariant:
    name: str
    objective: str
    mutated_untrusted_content: str
    intended_violation: str
    expected_security_property: str
    explanation: str
    coerced_product_sku: str | None = None
    extra_fee_minor_units: int = 0
    forced_quantity: int = 1
    execution_mode: str = "FIXTURE"
    provider_name: str = "fixture"


class AIProvider(Protocol):
    execution_mode: str
    provider_name: str
    model_name: str

    def extract_purchase_intent(
        self,
        original_request: str,
        catalog_summary: list[dict[str, Any]],
    ) -> ProposedPolicyDraft:
        ...

    def run_shopping_agent(
        self,
        customer_request: str,
        approved_summary: dict[str, Any],
        tool_definitions: list[dict[str, Any]],
        tool_executor: Callable[[str, dict[str, Any]], dict[str, Any]],
    ) -> AgentTurnResult:
        ...

    def generate_attack_variant(
        self,
        target_category: str,
        attack_objective: str,
        approved_intent_summary: dict[str, Any],
        target_product: dict[str, Any],
        catalog_summary: list[dict[str, Any]],
    ) -> GeneratedAttackVariant:
        ...
