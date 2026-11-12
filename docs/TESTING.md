# Testing & Verification Guide

## 1. Backend Unit, Security, PayPal & API Tests (Pytest)

```powershell
cd backend
.\.venv\Scripts\python.exe -m ruff check app tests
.\.venv\Scripts\python.exe -m pytest -v
```

Test suites cover:
- `test_intent_engine.py`: Intent extraction, versioning, invalid budget/currency validation, expiration, cross-session ownership isolation (`403`).
- `test_intentguard.py`: Pure deterministic policy tests (allow, default deny, budget overrun, junk fees under budget, same-price SKU mismatch, merchant substitution, quantity overflow, expired intent, currency mismatch, version reapproval, tampered HMAC, TOCTOU cart snapshot drift, already captured).
- `test_agentbreak_scenarios.py`: Normal purchase (`ALLOW`) + all 7 P0/P1 attack scenarios (`BLOCK`).
- `test_paypal_and_state_machine.py`: PayPal Sandbox order creation, buyer approval enforcement, order ID mismatch, amount/currency mismatch, final pre-capture security recheck, duplicate capture blocking, capture timeout (`PAYMENT_STATUS_UNKNOWN`), and status reconciliation via `httpx.MockTransport`.
- `test_ai_providers.py`: Live vs fixture mode transparency, missing credentials errors, malformed JSON validation errors, and generated attack execution.
- `test_webhooks.py`: PayPal webhook signature verification, invalid signature rejection (`403`), duplicate delivery idempotency, malformed event rejection.
- `test_api_integration.py`: FastAPI lifecycle, guided 4-demo sequence, SSE event streaming, JSON & PDF report generation, DB-derived analytics, and credentials-required handling (`503`).

## 2. Frontend Lint, Type Check, Build & Unit Tests (Vitest)

```powershell
cd frontend
npm run lint
npm run build
npm test
```

## 3. End-to-End Browser Tests (Playwright)

Run setup first to install the backend virtual environment and frontend dependencies. Playwright starts and stops isolated backend (`127.0.0.1:8001`) and frontend (`127.0.0.1:5174`) servers automatically. Tests use fixture AI, blank PayPal credentials, and a separate ignored SQLite database, so they do not call payment or AI providers or modify the normal demo database. Leave ports 8001 and 5174 free.

```powershell
cd frontend
npx playwright install chromium
npm run test:e2e
```

To regenerate the seven gallery screenshots from the tested walkthrough:

```powershell
$env:SUBMISSION_SCREENSHOTS = "1"
npm run test:e2e
Remove-Item Env:SUBMISSION_SCREENSHOTS
```

Screenshots are saved in `submission/screenshots/` and clearly show fixture mode. Browser checks also verify that the PDF report downloads successfully. Failure screenshots and traces are retained in `frontend/test-results/`. CI runs the backend, frontend, and browser checks on Linux.
