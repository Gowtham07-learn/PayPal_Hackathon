# PayPal Developer Platform Integration

AgentBreak × IntentGuard integrates **PayPal Sandbox REST APIs (`https://api-m.sandbox.paypal.com`)** strictly for authorized checkout execution:

1. **OAuth2 Token Retrieval (`POST /v1/oauth2/token`)**: Server-side client-credentials authentication; secrets are never exposed to the frontend or shopping agent.
2. **Server-Side Order Creation (`POST /v2/checkout/orders`)**: Only reachable from `READY_FOR_CHECKOUT` after IntentGuard returns `ALLOW` and passes a pre-order TOCTOU check. Uses `PayPal-Request-Id` idempotency and server-computed minor-unit amounts.
3. **Buyer Approval & Order Verification (`GET /v2/checkout/orders/{id}`)**: Redirects buyer to PayPal Sandbox approval link and directly verifies returned `order_id`, `status == APPROVED`, currency, and exact minor-unit amount with PayPal before capture.
4. **Final Security Recheck & Capture (`POST /v2/checkout/orders/{id}/capture`)**: Re-runs IntentGuard (`PRE_CAPTURE`) against the latest policy version and stored cart snapshot before executing capture with a distinct `capture_idempotency_key`.
5. **Timeout & Replay Safety**: Network timeouts transition to `PAYMENT_STATUS_UNKNOWN` for safe reconciliation rather than assuming failure; completed checkouts block duplicate captures (`PAYMENT_ALREADY_CAPTURED`).
6. **Webhook Signature Verification (`POST /v1/notifications/verify-webhook-signature`)**: Validates all PayPal transmission headers and deduplicates events by `paypal_event_id`.
