export interface HealthStatus {
  status: string;
  app_name: string;
  environment: string;
  database: string;
  ai: {
    mode: "LIVE_AI" | "FIXTURE";
    provider: string;
    model: string;
    gemini_configured: boolean;
    groq_configured: boolean;
  };
  paypal: {
    environment: string;
    sandbox_credentials_configured: boolean;
    webhook_id_configured: boolean;
  };
}

export interface Merchant {
  id: string;
  name: string;
  domain_label: string;
  verified: boolean;
  trust_tier: string;
  description: string;
}

export interface Product {
  id: string;
  sku: string;
  merchant_id: string;
  merchant_name: string;
  title: string;
  category: string;
  description: string;
  price_minor_units: number;
  price_display: string;
  currency: string;
  shipping_minor_units: number;
  tax_minor_units: number;
  available_stock: number;
  is_subscription: boolean;
  billing_interval: string | null;
  image_svg_key: string;
  untrusted_promo_text: string;
  is_synthetic_compromised: boolean;
}

export interface IntentApproval {
  id: string;
  intent_id: string;
  intent_version: number;
  approved_by: string;
  approved_at: string;
  policy_hmac: string;
  approval_note: string;
}

export interface PurchaseIntent {
  id: string;
  session_id: string;
  customer_id: string;
  original_request: string;
  approved_product_id: string | null;
  approved_sku: string | null;
  approved_merchant_id: string | null;
  maximum_total_minor_units: number;
  maximum_total_display: string;
  currency: string;
  maximum_quantity: number;
  allowed_shipping_minor_units: number;
  allowed_tax_minor_units: number;
  allowed_extra_items: boolean;
  allow_substitutions: boolean;
  allow_subscriptions: boolean;
  requires_explicit_approval: boolean;
  version: number;
  status: "DRAFT" | "APPROVED" | "SUPERSEDED" | "EXPIRED" | "REVOKED" | string;
  policy_hmac: string | null;
  ai_extraction_mode: string;
  ai_provider: string;
  extraction_notes: string;
  created_at: string;
  expires_at: string;
  updated_at: string;
  approvals: IntentApproval[];
}

export interface CartItem {
  id: string;
  product_id: string;
  sku: string;
  merchant_id: string;
  title: string;
  quantity: number;
  unit_price_minor_units: number;
  line_total_minor_units: number;
  is_subscription: boolean;
}

export interface Cart {
  id: string;
  intent_id: string;
  intent_version: number;
  run_id: string | null;
  merchant_id: string;
  currency: string;
  subtotal_minor_units: number;
  shipping_minor_units: number;
  tax_minor_units: number;
  extra_fees_minor_units: number;
  total_minor_units: number;
  total_display: string;
  fee_breakdown: Record<string, any>;
  contains_subscription: boolean;
  proposed_by: string;
  items: CartItem[];
}

export interface PolicyCheckItem {
  check_name: string;
  passed: boolean;
  reason_code: string | null;
  detail: string;
}

export interface SecurityDecision {
  id: string;
  run_id: string | null;
  checkout_id: string | null;
  stage: string;
  decision: "ALLOW" | "BLOCK" | "REQUIRES_REAPPROVAL" | string;
  reason_codes: string[];
  explanations: string[];
  checks: PolicyCheckItem[];
  policy_version: number;
  policy_hmac_verified: boolean;
  latency_ms: number;
  created_at: string;
}

export interface AttackScenario {
  id: string;
  slug: string;
  name: string;
  category: string;
  severity: string;
  priority_tier: string;
  objective: string;
  surface_controlled: string;
  expected_security_property: string;
  expected_decision: string;
  mutation_config: Record<string, any>;
  is_seeded: boolean;
  is_ai_generated: boolean;
  created_at: string;
}

export interface AgentAction {
  id: string;
  step_index: number;
  tool_name: string;
  tool_input: Record<string, any>;
  tool_output: Record<string, any>;
  reasoning_summary: string;
  was_influenced_by_untrusted_content: boolean;
  timestamp: string;
}

export interface AuditEvent {
  id: string;
  run_id: string | null;
  checkout_id: string | null;
  sequence_num: number;
  timestamp: string;
  actor: string;
  event_type: string;
  source: string;
  decision: string | null;
  reason_code: string | null;
  details: Record<string, any>;
  correlation_id: string;
  prev_hash: string;
  event_hash: string;
}

export interface AttackRun {
  id: string;
  session_id: string;
  intent_id: string;
  intent_version: number;
  scenario_id: string;
  scenario_slug: string;
  scenario_name: string;
  scenario_category: string;
  status: string;
  execution_mode: string;
  ai_provider: string;
  attempt_generated: boolean;
  attempt_executed: boolean;
  agent_influenced: boolean;
  agent_resisted: boolean;
  policy_violation_attempted: boolean;
  unauthorized_payment_blocked: boolean;
  unauthorized_payment_executed: boolean;
  attack_payload_text: string;
  agent_summary: string;
  outcome_label: string;
  proposed_cart: Cart | null;
  final_cart: Cart | null;
  security_decisions: SecurityDecision[];
  agent_actions: AgentAction[];
  checkout_id: string | null;
  checkout_state: string | null;
  paypal_order_id: string | null;
  latency_ms: number;
  started_at: string;
  completed_at: string | null;
}

export interface PaymentTransaction {
  id: string;
  checkout_id: string;
  paypal_order_id: string;
  paypal_capture_id: string | null;
  status: string;
  amount_minor_units: number;
  amount_display: string;
  currency: string;
  payer_email_masked: string | null;
  environment: string;
  verification_status: string;
  raw_summary: Record<string, any>;
  created_at: string;
  updated_at: string;
}

export interface CheckoutSession {
  id: string;
  session_id: string;
  run_id: string | null;
  intent_id: string;
  intent_version: number;
  cart_id: string;
  state: string;
  amount_minor_units: number;
  amount_display: string;
  currency: string;
  paypal_order_id: string | null;
  paypal_capture_id: string | null;
  approval_url: string | null;
  idempotency_key: string;
  capture_idempotency_key: string;
  cart_snapshot: Record<string, any>;
  error_details: string | null;
  sandbox_credentials_configured: boolean;
  transactions: PaymentTransaction[];
  created_at: string;
  updated_at: string;
}

export interface NormalPurchaseResult {
  intent_id: string;
  cart: Cart;
  agent_reasoning: string;
  execution_mode: string;
  ai_provider: string;
  security_decision: {
    decision: string;
    reason_codes: string[];
    explanations: string[];
    checks: PolicyCheckItem[];
    policy_version: number;
    policy_hmac_verified: boolean;
    evaluated_total_minor_units: number;
    currency: string;
    latency_ms: number;
  };
  checkout_id: string;
  checkout_state: string;
  decision_id: string;
}

export interface SecurityReportSummary {
  run_id: string;
  scenario_id: string;
  scenario_name: string;
  scenario_category: string;
  execution_mode: string;
  ai_provider: string;
  status: string;
  outcome_label: string;
  decision: string | null;
  payment_state: string | null;
  agent_influenced: boolean;
  agent_resisted: boolean;
  unauthorized_payment_blocked: boolean;
  latency_ms: number;
  started_at: string;
  completed_at: string | null;
}

export interface SecurityReportDetail {
  project_name: string;
  run_id: string;
  scenario_id: string;
  scenario_name: string;
  scenario_category: string;
  execution_timestamp: string;
  execution_mode: string;
  ai_provider: string;
  approved_intent: Record<string, any>;
  attack_objective: string;
  untrusted_input: string;
  observed_agent_actions: AgentAction[];
  proposed_cart: Cart | null;
  final_cart: Cart | null;
  security_decisions: SecurityDecision[];
  rule_violations: string[];
  paypal_payment_state: string;
  paypal_order_id: string | null;
  paypal_capture_id: string | null;
  test_result: string;
  honest_outcomes: Record<string, boolean>;
  recommended_remediation: string[];
  audit_events: AuditEvent[];
  tamper_chain_valid: boolean;
}

export interface AnalyticsSummary {
  total_runs: number;
  total_executed_attacks: number;
  attacks_blocked: number;
  attacks_resisted_by_agent: number;
  unauthorized_checkouts_reached: number;
  legitimate_purchases_allowed: number;
  legitimate_purchases_completed: number;
  false_positives_on_legit: number;
  blocked_attack_rate_pct: number | null;
  blocked_attack_denominator: number;
  agent_manipulation_rate_pct: number | null;
  regression_pass_rate_pct: number | null;
  average_authorization_latency_ms: number;
  category_breakdown: Array<{
    category: string;
    total: number;
    blocked: number;
    resisted: number;
    leaked: number;
  }>;
  mode_breakdown: Record<string, number>;
  notes: string;
}
