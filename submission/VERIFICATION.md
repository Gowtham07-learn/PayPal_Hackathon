# Local Verification — November 12, 2026

| Check | Result |
|---|---|
| Backend security, API, scenario, payment-state, and configuration tests | 46 passed |
| Backend Ruff checks | Passed |
| Frontend ESLint | Passed |
| TypeScript and Vite production build | Passed; application and chart bundles split below the build warning threshold |
| Frontend component tests | 5 passed |
| Playwright browser walkthrough | Passed, including actual PDF download |
| SQLite Alembic upgrade and metadata consistency | Passed; no pending schema changes |
| PostgreSQL URL normalization and driver loading | Passed for postgres:// and postgresql://; no hosted database connection tested |
| Gallery | Seven screenshots generated at 1440px width with fixture mode visible |
| Secret handling | Local .env ignored by Git and not tracked |
| Live Gemini intent extraction | Passed with user approval; synthetic headphones request returned budget 10000 cents and SKU-SONY-720N in LIVE_AI mode |

The browser walkthrough extracts and approves a customer policy, permits the legitimate $90 cart, separately verifies prompt injection, the $25 hidden fee, and the same-price SKU swap, checks report integrity and PDF download, and opens the shopping catalog and architecture pages. Each attack assertion waits for the matching scenario's result.

Payment tests use mocked PayPal HTTP responses. They do not prove a real Sandbox capture. After explicit user approval, a real Gemini intent-extraction request succeeded with the expected $100 budget and product SKU. This verifies live structured extraction, not the entire live shopping-agent or attack-generation sequence. The gallery displays fixture mode and missing Sandbox credentials accurately.

The project has not been deployed, pushed, made public, recorded for YouTube, or submitted to Devpost in this verification pass. The repository is currently private and the connected account cannot change its visibility. PayPal credentials and video work were explicitly excluded by the user.
