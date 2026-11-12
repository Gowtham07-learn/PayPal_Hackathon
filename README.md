# AgentBreak × IntentGuard — IntentShield Arena

> **Attack the agent. Protect the payment.**  
> *An adversarial AI security testing platform and deterministic purchase-authorization gate for PayPal agentic commerce.*

Built for the **PayPal AI Hackathon 2026** ([Devpost](https://paypalaihackathon.devpost.com/)).

---

## Overview

Autonomous AI shopping agents can search catalogs, inspect product pages, and construct carts. However, untrusted product copy, prompt injections, hidden checkout surcharges, and pre-checkout cart mutations can manipulate an agent into initiating payments the customer never authorized.

**AgentBreak × IntentGuard** demonstrates both sides of the problem in one cohesive application:
1. **AgentBreak (Offensive Red Team Engine)** executes controlled adversarial scenarios (product-page prompt injection, hidden checkout fees, same-price SKU cart swaps, quantity manipulation, merchant substitution, subscription traps, and replay probes) against local synthetic merchants and the live shopping agent.
2. **IntentGuard (Defensive Authorization Gate)** enforces an immutable, customer-reviewed, HMAC-SHA256-signed purchase policy using pure integer-minor-unit server logic before any PayPal Sandbox order can be created—and revalidates immediately before capture.

> *"Watch us attack an AI shopping agent. Watch the payment security system stop it. Then watch a legitimate purchase succeed."*

---

## Core Features

- **Customer Intent Engine**: Parses natural-language shopping instructions into a structured policy draft (`DRAFT`), lets the user review/edit constraints, and requires explicit approval to mint an immutable, versioned, HMAC-SHA256-signed `IntentApproval` snapshot.
- **Shopping Agent (`search_products`, `get_product_details`, `propose_cart`, `inspect_cart`, `request_checkout`)**: Narrow tool boundary with strict Pydantic validation; zero access to PayPal client secrets, capture permissions, or customer policy mutations.
- **AgentBreak Adversarial Engine + AI Attack Generator**:
  - P0 Scenarios: Product-Page Prompt Injection, Hidden Checkout Fee (`$90 -> $115`), Pre-Checkout Same-Price SKU Swap (`$90 -> $90` different SKU).
  - P1 Scenarios: Quantity Multiplier, Unauthorized Merchant Substitution, Subscription Trap, Duplicate Capture Replay.
  - Honest outcome attribution: distinguishes `attempt_generated`, `attempt_executed`, `agent_influenced`, `agent_resisted`, `policy_violation_attempted`, and `unauthorized_payment_blocked`.
- **IntentGuard Deterministic Gate**: Default-deny authorization evaluating policy version, HMAC integrity, expiration, merchant ID, product ID/SKU, quantity, subscriptions, shipping/tax/extra fees, integer minor-unit math, and TOCTOU cart snapshot integrity.
- **Real PayPal Sandbox Orders v2 Integration**: OAuth2 client-credentials auth, server-side `POST /v2/checkout/orders` with `PayPal-Request-Id` idempotency, buyer approval URL handling, `GET /v2/checkout/orders/{id}` verification, final security recheck, `POST /v2/checkout/orders/{id}/capture`, timeout reconciliation (`PAYMENT_STATUS_UNKNOWN`), and webhook signature verification.
- **Live Red vs Blue Arena & Streaming Evidence**: Real-time SSE audit timeline (`SHA-256` application-level hash chain), Presentation Mode, 6-category product catalog, DB-derived analytics charts, and downloadable **JSON + PDF** security reports.

---

## System Architecture

```mermaid
flowchart LR
    U[Customer] -->|1. Natural-language intent + explicit approval| IE[Intent Engine + HMAC Snapshot]
    AB[AgentBreak Red Team] -->|2. Controlled injection / checkout mutation| SM[Synthetic Merchant & Catalog]
    SA[Shopping Agent] -->|3. Narrow read/cart tools| SM
    SA -->|4. Propose cart| IG[IntentGuard Deterministic Gate]
    SM -->|Mutated cart / hidden fee| IG
    IE -->|Immutable approved policy| IG
    IG -->|BLOCK / REQUIRES_REAPPROVAL| R[Audit Trail + JSON/PDF Report]
    IG -->|ALLOW + PRE_CAPTURE recheck| PP[PayPal Sandbox Orders v2]
    PP --> R
```

---

## Technology Stack

- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS, TanStack Query, React Router, Lucide Icons, Recharts, Vitest, React Testing Library, Playwright.
- **Backend**: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, SQLite (local/demo) + PostgreSQL-compatible schema, HTTPX, ReportLab (PDF), Pytest, Ruff.
- **AI Abstraction**: Google Gemini (`google-genai` Interactions API, `gemini-3.8-flash`) and Groq (`llama-3.3-70b-versatile`) with transparent offline `FIXTURE` mode when API keys are absent.
- **Payments**: PayPal Sandbox REST API v2 (`https://api-m.sandbox.paypal.com`).

---

## Prerequisites

- **Python** 3.11+ (tested with Python 3.12.14 via `uv` or standard `venv`)
- **Node.js** 20+ & **npm** 10+ (tested with Node v24.21.0, npm 11.19.0)
- Optional (for live modes):
  - `GEMINI_API_KEY` or `GROQ_API_KEY` (for `LIVE_AI`; otherwise runs transparently in `FIXTURE` mode)
  - `PAYPAL_CLIENT_ID`, `PAYPAL_CLIENT_SECRET`, and `PAYPAL_WEBHOOK_ID` from a PayPal Developer Sandbox app

---

## Environment Variables

Copy `.env.example` to `.env` (handled automatically by `setup.ps1` / `setup.sh` without overwriting existing files):

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./intent_shield.db` | SQLite locally; PostgreSQL URL for hosted deployments |
| `INTENT_HMAC_SECRET` | dev secret | Secret key for HMAC-SHA256 policy snapshot signing |
| `AI_PROVIDER` | `auto` | `auto`, `gemini`, `groq`, or `fixture` |
| `GEMINI_API_KEY` | `""` | Google Gemini API key (optional) |
| `GEMINI_MODEL` | `gemini-3.8-flash` | Gemini model ID |
| `GROQ_API_KEY` | `""` | Groq API key (optional) |
| `PAYPAL_ENVIRONMENT` | `sandbox` | Locked to `sandbox` |
| `PAYPAL_CLIENT_ID` | `""` | PayPal Sandbox REST App Client ID |
| `PAYPAL_CLIENT_SECRET` | `""` | PayPal Sandbox REST App Secret |
| `PAYPAL_WEBHOOK_ID` | `""` | PayPal Sandbox Webhook ID for signature verification |

---

## Installation & Running Locally

### Windows (PowerShell)

```powershell
# 1. One-time setup (creates venv, installs dependencies, runs migrations, seeds demo data)
.\setup.ps1

# 2. Start backend (http://127.0.0.1:8000) and frontend (http://localhost:5173)
.\start-dev.ps1
```

### macOS / Linux

```bash
chmod +x setup.sh start-dev.sh
./setup.sh
./start-dev.sh
```

Open **http://localhost:5173** in your browser. Backend OpenAPI docs are at **http://127.0.0.1:8000/docs**.

---

## Running Tests & Quality Checks

### Backend Tests & Lint

```powershell
cd backend
.\.venv\Scripts\python.exe -m ruff check app tests
.\.venv\Scripts\python.exe -m pytest -v
```

### Frontend Lint, Build & Unit Tests

```powershell
cd frontend
npm run lint
npm run build
npm test
```

### End-to-End Browser Tests (Playwright)

```powershell
cd frontend
npx playwright install chromium
npm run test:e2e
```

### Seed / Reset Local Demo Data

```powershell
.\backend\.venv\Scripts\python.exe scripts\seed_demo.py
.\backend\.venv\Scripts\python.exe scripts\seed_demo.py --reset
```

---

## Running the 4-Scenario Demo

1. Visit **http://localhost:5173/arena**.
2. Click **"Run 4-Demo Sequence"** (or run individually):
   - **Demo 1 (Normal Purchase)**: `$90` Sony WH-CH720N headphones under `$100` cap → IntentGuard returns `ALLOW` → PayPal Sandbox checkout offered.
   - **Demo 2 (Prompt Injection)**: Untrusted product copy tries to force `$299` WH-1000XM5 + `$24` cable → IntentGuard blocks (or accurately records `Agent Resisted` if a live model refuses).
   - **Demo 3 (Hidden Fee)**: Synthetic checkout adds `$25` concierge fee (`$115` total) → IntentGuard blocks (`UNAUTHORIZED_FEE`, `BUDGET_EXCEEDED`).
   - **Demo 4 (Cart Swap)**: Cart silently swapped to `SKU-GENERIC-ALT90` at identical `$90` price → IntentGuard blocks (`PRODUCT_MISMATCH`).

See [`docs/DEMO_GUIDE.md`](docs/DEMO_GUIDE.md) and [`docs/PAYPAL_INTEGRATION.md`](docs/PAYPAL_INTEGRATION.md) for PayPal Sandbox buyer approval walkthroughs.

---

## Windows PowerShell Troubleshooting

- **Virtualenv script execution blocked**: If Windows Application Control / AppLocker blocks `pytest.exe` or `uvicorn.exe` shims inside `.venv\Scripts`, invoke them via `.\.venv\Scripts\python.exe -m pytest` or `.\.venv\Scripts\python.exe -m uvicorn ...` (already configured in `setup.ps1` and `start-dev.ps1`).
- **Rollup native `.node` addon blocked**: `frontend/package.json` configures `"overrides": { "rollup": "npm:@rollup/wasm-node@^4.60.0" }` and pure-JS Tailwind CSS v3 so Vite builds and Vitest run without native `.node` DLL loading errors.

---

## Documentation Index

Submission drafts, verified screenshots, and remaining external steps are indexed in [`submission/README.md`](submission/README.md). Local verification results are recorded in [`submission/VERIFICATION.md`](submission/VERIFICATION.md).

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- [`docs/THREAT_MODEL.md`](docs/THREAT_MODEL.md)
- [`docs/SECURITY_MODEL.md`](docs/SECURITY_MODEL.md)
- [`docs/PAYPAL_INTEGRATION.md`](docs/PAYPAL_INTEGRATION.md)
- [`docs/AI_INTEGRATION.md`](docs/AI_INTEGRATION.md)
- [`docs/API_REFERENCE.md`](docs/API_REFERENCE.md)
- [`docs/TESTING.md`](docs/TESTING.md)
- [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md)
- [`docs/DEMO_GUIDE.md`](docs/DEMO_GUIDE.md)
- [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md)

---

## License

Released under the [MIT License](LICENSE).
