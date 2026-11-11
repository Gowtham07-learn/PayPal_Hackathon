# Full Project Description

## Inspiration
AI shopping agents are rapidly gaining the ability to browse catalogs, read merchant product pages, build carts, and initiate payments. Yet most demos assume merchant pages are benign. In reality, untrusted product copy, indirect prompt injections, hidden checkout surcharges, and pre-checkout cart swaps can coerce an autonomous agent into buying something the customer never authorized. We asked a simple question: **How do you test an autonomous shopping agent against real commerce attacks—and guarantee that even a tricked AI cannot push an unauthorized PayPal payment through?**

## What It Does
**AgentBreak × IntentGuard (IntentShield Arena)** demonstrates both sides of agentic commerce security inside one cohesive application:
1. **Customer Intent Engine**: Translates natural-language shopping instructions (e.g., *"Buy Sony WH-CH720N headphones under $100 with no extra items or subscriptions"*) into a structured policy draft (`DRAFT`), lets the customer review and edit constraints, and requires explicit human approval to produce an immutable, versioned, HMAC-SHA256-signed policy snapshot.
2. **Autonomous Shopping Agent**: Explores a seeded 6-category catalog using narrow, schema-validated tools (`search_products`, `get_product_details`, `propose_cart`, `inspect_cart`, `request_checkout`) with zero access to PayPal secrets or policy approval records.
3. **AgentBreak (Offensive Red Team Engine)**: Executes controlled adversarial scenarios exclusively against synthetic local merchant fixtures—including Product-Page Prompt Injection, Hidden Checkout Fees (`$90 -> $115`), Same-Price SKU Cart Swaps (`$90 -> $90`), Quantity Manipulation, Merchant Substitution, Subscription Traps, and Duplicate Capture Replays—plus an AI-driven attack variant generator.
4. **IntentGuard (Deterministic Defensive Gate)**: Evaluates every proposed and final transaction server-side using integer minor-unit arithmetic and constant-time HMAC verification against the customer-approved snapshot. Returns `ALLOW`, `BLOCK`, or `REQUIRES_REAPPROVAL` with explicit reason codes, and rechecks order and cart integrity immediately prior to PayPal capture.
5. **PayPal Sandbox Integration & Evidence Reporting**: Only `ALLOW`ed purchases advance through a 15-state Payment State Machine into PayPal Sandbox Orders v2 (`POST /v2/checkout/orders`, buyer approval verification, final pre-capture IntentGuard recheck, `POST /v2/checkout/orders/{id}/capture`, idempotent `PayPal-Request-Id` headers, and webhook signature verification). Blocked attacks never initiate a PayPal order. Every run emits an SSE-streamed, SHA-256 hash-chained audit trail exportable as JSON or PDF.

## How We Built It
- **Backend**: Modular Python 3.12 monolith built with FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic migrations, SQLite (with documented PostgreSQL path), HTTPX, and ReportLab.
- **AI Provider Abstraction**: Integrates Google Gemini (`google-genai` Interactions API with `gemini-3.8-flash`) and Groq (`llama-3.3-70b-versatile`) with a transparently labeled offline `FIXTURE` mode when API keys are omitted.
- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS, TanStack Query, React Router, Recharts, and Lucide icons featuring a 7-page dark cybersecurity/fintech interface with a real-time Red vs Blue Arena and Presentation Mode.
