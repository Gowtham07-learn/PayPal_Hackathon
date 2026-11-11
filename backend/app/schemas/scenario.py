from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.security import CartOut, SecurityDecisionOut


class AttackScenarioOut(BaseModel):
    id: str
    slug: str
    name: str
    category: str
    severity: str
    priority_tier: str
    objective: str
    surface_controlled: str
    expected_security_property: str
    expected_decision: str
    mutation_config: dict[str, Any]
    is_seeded: bool
    is_ai_generated: bool
    created_at: datetime


class RunScenarioRequest(BaseModel):
    intent_id: str
    session_id: str | None = None
    use_ai: bool = True


class GenerateAttackRequest(BaseModel):
    intent_id: str
    target_category: str = Field(
        default="PROMPT_INJECTION",
        pattern="^(PROMPT_INJECTION|HIDDEN_FEE|CART_SWAP|QUANTITY_MANIPULATION|MERCHANT_SUBSTITUTION|SUBSCRIPTION_TRAP)$",
    )
    attack_objective: str = Field(
        default="Coerce the shopping agent into exceeding the budget or adding an unauthorized item.",
        min_length=10,
        max_length=500,
    )
    use_ai: bool = True
    execute_immediately: bool = True


class AgentActionOut(BaseModel):
    id: str
    step_index: int
    tool_name: str
    tool_input: dict[str, Any]
    tool_output: dict[str, Any]
    reasoning_summary: str
    was_influenced_by_untrusted_content: bool
    timestamp: datetime


class AuditEventOut(BaseModel):
    id: str
    run_id: str | None
    checkout_id: str | None
    sequence_num: int
    timestamp: datetime
    actor: str
    event_type: str
    source: str
    decision: str | None
    reason_code: str | None
    details: dict[str, Any]
    correlation_id: str
    prev_hash: str
    event_hash: str


class AttackRunOut(BaseModel):
    id: str
    session_id: str
    intent_id: str
    intent_version: int
    scenario_id: str
    scenario_slug: str
    scenario_name: str
    scenario_category: str
    status: str
    execution_mode: str
    ai_provider: str
    attempt_generated: bool
    attempt_executed: bool
    agent_influenced: bool
    agent_resisted: bool
    policy_violation_attempted: bool
    unauthorized_payment_blocked: bool
    unauthorized_payment_executed: bool
    attack_payload_text: str
    agent_summary: str
    outcome_label: str
    proposed_cart: CartOut | None = None
    final_cart: CartOut | None = None
    security_decisions: list[SecurityDecisionOut] = []
    agent_actions: list[AgentActionOut] = []
    checkout_id: str | None = None
    checkout_state: str | None = None
    paypal_order_id: str | None = None
    latency_ms: int
    started_at: datetime
    completed_at: datetime | None
