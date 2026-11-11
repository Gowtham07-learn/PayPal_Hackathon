from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.schemas.scenario import AgentActionOut, AuditEventOut
from app.schemas.security import CartOut, SecurityDecisionOut


class SecurityReportSummaryOut(BaseModel):
    run_id: str
    scenario_id: str
    scenario_name: str
    scenario_category: str
    execution_mode: str
    ai_provider: str
    status: str
    outcome_label: str
    decision: str | None
    payment_state: str | None
    agent_influenced: bool
    agent_resisted: bool
    unauthorized_payment_blocked: bool
    latency_ms: int
    started_at: datetime
    completed_at: datetime | None


class SecurityReportDetailOut(BaseModel):
    project_name: str = "AgentBreak x IntentGuard (IntentShield Arena)"
    run_id: str
    scenario_id: str
    scenario_name: str
    scenario_category: str
    execution_timestamp: datetime
    execution_mode: str
    ai_provider: str
    approved_intent: dict[str, Any]
    attack_objective: str
    untrusted_input: str
    observed_agent_actions: list[AgentActionOut]
    proposed_cart: CartOut | None
    final_cart: CartOut | None
    security_decisions: list[SecurityDecisionOut]
    rule_violations: list[str]
    paypal_payment_state: str
    paypal_order_id: str | None
    paypal_capture_id: str | None
    test_result: str
    honest_outcomes: dict[str, bool]
    recommended_remediation: list[str]
    audit_events: list[AuditEventOut]
    tamper_chain_valid: bool


class AnalyticsSummaryOut(BaseModel):
    total_runs: int
    total_executed_attacks: int
    attacks_blocked: int
    attacks_resisted_by_agent: int
    unauthorized_checkouts_reached: int
    legitimate_purchases_allowed: int
    legitimate_purchases_completed: int
    false_positives_on_legit: int
    blocked_attack_rate_pct: float | None
    blocked_attack_denominator: int
    agent_manipulation_rate_pct: float | None
    regression_pass_rate_pct: float | None
    average_authorization_latency_ms: float
    category_breakdown: list[dict[str, Any]]
    mode_breakdown: dict[str, int]
    notes: str
