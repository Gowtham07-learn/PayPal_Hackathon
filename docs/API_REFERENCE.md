# API Reference

All endpoints live under `/api` and are documented interactively via FastAPI OpenAPI at `http://127.0.0.1:8000/docs`. Session-owned and payment-sensitive endpoints require `X-Session-Id` and HMAC-signed `X-Session-Token` headers issued by `POST /api/sessions`.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Health status, DB check, AI mode (`LIVE_AI` vs `FIXTURE`), PayPal config status |
| `POST` | `/api/sessions` | Issue server-generated session ID + HMAC-SHA256 `session_token` |
| `GET` | `/api/merchants` | List seeded merchants & trust tiers |
| `GET` | `/api/products` | List 6+ category catalog (optional `?category=` filter) |
| `GET` | `/api/products/{id}` | Retrieve product & merchant page copy |
| `GET` | `/api/intents` | List customer purchase intents (`?session_id=`) |
| `POST` | `/api/intents` | Parse natural-language request into `DRAFT` policy (rate-limited) |
| `GET` | `/api/intents/{id}` | Fetch intent details and approval history |
| `PATCH` | `/api/intents/{id}` | Edit constraints (increments version & forces reapproval) |
| `POST` | `/api/intents/{id}/approve` | Explicitly approve & HMAC-SHA256 sign current policy version |
| `GET` | `/api/scenarios` | List seeded + AI-generated attack scenarios |
| `POST` | `/api/scenarios/generate` | Generate controlled attack variant & optionally execute (rate-limited) |
| `POST` | `/api/scenarios/{id}/run` | Execute attack scenario through Agent + IntentGuard |
| `GET` | `/api/runs` | List attack runs |
| `GET` | `/api/runs/{id}` | Fetch full run details, carts, agent actions, and decisions |
| `GET` | `/api/runs/{id}/events` | Fetch SHA-256 hash-chained audit events for a run |
| `GET` | `/api/runs/{id}/stream` | Server-Sent Events (`text/event-stream`) timeline stream |
| `POST` | `/api/agent/shopping/start` | Execute Shopping Agent against an approved intent |
| `GET` | `/api/agent/shopping/{cart_id}` | Inspect proposed cart |
| `POST` | `/api/checkout/validate` | Validate cart with IntentGuard (`PRE_ORDER`) |
| `POST` | `/api/checkout/create-order` | Create PayPal Sandbox Orders v2 order (`READY_FOR_CHECKOUT` only) |
| `POST` | `/api/checkout/{id}/capture` | Reverify PayPal order, re-run IntentGuard (`PRE_CAPTURE`), and capture |
| `POST` | `/api/checkout/{id}/cancel` | Cancel pending PayPal checkout |
| `GET` | `/api/checkout/{id}/status` | Reconcile uncertain/pending PayPal status with PayPal Orders v2 |
| `POST` | `/api/paypal/webhook` | Verified PayPal Sandbox webhook receiver |
| `GET` | `/api/reports` | List security reports |
| `GET` | `/api/reports/{id}` | Full security report with tamper-chain verification |
| `GET` | `/api/reports/{id}/export` | Download report (`?format=json` or `?format=pdf`) |
| `GET` | `/api/analytics/summary` | DB-derived analytics metrics with explicit denominators |
| `POST` | `/api/demos/setup-intent` | Create & approve canonical `$100 Sony WH-CH720N` demo policy |
| `POST` | `/api/demos/normal-purchase` | Execute Demo 1 (Legitimate Purchase) |
| `POST` | `/api/demos/run-sequence` | Execute Demos 1–4 sequentially |
| `POST` | `/api/demos/reset` | Reset demo runs/intents and re-seed baseline catalog |
