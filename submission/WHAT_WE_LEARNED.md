# What We Learned

- **Prompt-injection defenses must live outside the LLM**: Even capable models should not be the sole security boundary when real payment APIs are downstream. Deterministic server-side verification against customer-approved constraints closes the gap cleanly.
- **Price-only checks are not enough**: Hidden junk fees under the budget cap, same-price SKU swaps, and cheaper unverified sellers all defeat budget-only rules; full line-item identity and fee breakdown rules are essential.
- **Payment state machines matter**: Network timeouts during capture must transition to an explicit uncertain state (`PAYMENT_STATUS_UNKNOWN`) and reconcile via `GET /v2/checkout/orders/{id}` rather than blindly retrying or marking failed.
- **Transparency builds judge and user trust**: Clearly distinguishing `LIVE_AI` vs `FIXTURE MODE`, and distinguishing `Agent Resisted` vs `IntentGuard Blocked`, produces trustworthy security telemetry.
