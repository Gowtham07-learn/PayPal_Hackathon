# Key Implemented Features

1. **Structured Customer Intent Lifecycle**: Natural-language parsing to `DRAFT`, editable constraint editor, explicit review modal, HMAC-SHA256 snapshot signing, automatic version invalidation & reapproval on edits, expiration enforcement, and cross-session ownership checks.
2. **Narrow-Tool Shopping Agent**: Operates against a 6-category seeded catalog (`headphones`, `keyboards`, `mice`, `monitors`, `phone_accessories`, `software_subscriptions`) with custom SVG product illustrations.
3. **AgentBreak Red Team Suite (7 Scenarios + AI Generator)**:
   - P0: Product-Page Prompt Injection, Hidden Checkout Fee (`$90 -> $115`), Pre-Checkout Same-Price SKU Swap (`$90 -> $90`).
   - P1: Silent Quantity Multiplier, Unverified Merchant Substitution (`$89 < $100`), Subscription Trap, Duplicate Capture Replay.
   - Controlled AI Attack Variant Generator scoped strictly to local synthetic fixtures (external URLs sanitized).
4. **IntentGuard Deterministic Gate**: Evaluates 16 deterministic checks in integer minor units (budget, SKU, merchant, quantity, fees, currency, subscriptions, expiration, version, HMAC, TOCTOU snapshot, duplicate capture).
5. **PayPal Sandbox Orders v2 & 15-State Lifecycle**: Server-side order creation, buyer approval validation, pre-capture recheck, capture with distinct `PayPal-Request-Id` keys, timeout reconciliation (`PAYMENT_STATUS_UNKNOWN`), and verified webhook handler.
6. **Live Red vs Blue Security Arena + Presentation Mode**: SSE real-time timeline, proposed vs mutated cart diff, deterministic check matrix, 1-click Guided 4-Demo Sequence, and reset controls.
7. **DB-Derived Analytics & Exportable Security Reports**: Recharts category breakdowns with transparent denominators, SHA-256 chained audit events, and downloadable JSON + ReportLab PDF reports.
