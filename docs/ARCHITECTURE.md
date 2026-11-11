# System Architecture

AgentBreak × IntentGuard (**IntentShield Arena**) is implemented as a modular monolith separating untrusted commerce inputs, AI reasoning, deterministic security verification, and PayPal Sandbox payment execution.

## Component Boundaries

```mermaid
flowchart TB
    subgraph Client [React + TypeScript Frontend]
        UI[7 Pages: Landing, Arena, Intent Builder, Agent, Attacks, Reports, Architecture]
    end

    subgraph API [FastAPI Backend]
        Routes["/api/* REST + SSE Endpoints"]
        IntentEng[Intent Engine]
        Agent[Shopping Agent]
        Break[AgentBreak Harness & Attack Generator]
        Guard[IntentGuard Deterministic Policy Engine]
        State[Payment State Machine]
        Audit[SHA-256 Audit Service + SSE Broker]
        Report[JSON & ReportLab PDF Generator]
    end

    subgraph External [External Services & Storage]
        DB[(SQLite / PostgreSQL)]
        AI[Gemini / Groq / Fixture Provider]
        PayPal[PayPal Sandbox Orders v2]
    end

    UI <-->|JSON / SSE| Routes
    Routes --> IntentEng
    Routes --> Agent
    Routes --> Break
    Routes --> State
    Routes --> Report
    Break --> Agent
    Break --> Guard
    Agent --> AI
    IntentEng --> AI
    State --> Guard
    State --> PayPal
    Guard --> Audit
    Audit --> DB
    State --> DB
```

## Module Responsibilities

1. **Intent Engine (`backend/app/engines/intent_engine.py`)**: Converts natural-language requests into structured drafts (`PurchaseIntent`), handles versioning, invalidates prior approvals on edits, and signs approved snapshots (`IntentApproval`) using HMAC-SHA256.
2. **Shopping Agent (`backend/app/engines/shopping_agent/agent.py`)**: Exposes five narrow tools (`search_products`, `get_product_details`, `propose_cart`, `inspect_cart`, `request_checkout`). Computes authoritative line-item totals server-side from catalog rows.
3. **AgentBreak (`backend/app/engines/agentbreak/harness.py`)**: Applies controlled untrusted mutations (injected page text or post-agent checkout mutations) and tracks honest execution outcomes (`agent_influenced`, `agent_resisted`, `unauthorized_payment_blocked`).
4. **IntentGuard (`backend/app/engines/intentguard/policy.py`)**: Pure Python evaluation function operating solely on integer minor units and server-stored HMAC-verified snapshots.
5. **Checkout & Payment State Machine (`backend/app/services/checkout_service.py`)**: Enforces 15 explicit states with per-checkout locking, PayPal Orders v2 integration, pre-capture TOCTOU rechecks, and timeout reconciliation.
6. **Observability & Reporting (`backend/app/services/audit_service.py`, `backend/app/reporting/generator.py`)**: Append-only SHA-256 chained audit trail streamed via SSE and exported to JSON and PDF.
