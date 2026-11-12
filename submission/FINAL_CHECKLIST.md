# Final Submission Checklist

Status on **November 12, 2026**: local application and submission materials prepared. Final Devpost submission remains pending the external items below. Do not describe fixture screenshots or mocked payment tests as completed PayPal transactions.

## Locally Verified & Code Complete
- [x] Backend FastAPI application starts cleanly and passes health check (`/api/health`).
- [x] SQLite database initializes via Alembic migrations and idempotent seed script (`6` product categories, `4` merchants, `7` P0/P1 attack scenarios).
- [x] Customer Intent Engine supports extraction, editing, versioning, HMAC-SHA256 signing, expiration, and reapproval.
- [x] Shopping Agent uses narrow schema-validated tools and cannot access PayPal secrets or policy approvals.
- [x] AgentBreak executes all 7 scenarios + AI-generated variants scoped to local synthetic merchants.
- [x] IntentGuard enforces deterministic integer minor-unit authorization before order creation and before capture.
- [x] PayPal Sandbox REST v2 client implemented (OAuth2, Orders v2 create/get/capture, `PayPal-Request-Id` idempotency, timeout reconciliation, webhook verification).
- [x] Frontend 7-page React + TypeScript application builds cleanly (`tsc -b && vite build`) with zero lint errors.
- [x] Automated tests executed and passing: backend `pytest` (46 tests), frontend `vitest` (5 tests), and browser `playwright` E2E (1 complete walkthrough with PDF download).
- [x] Seven gallery screenshots generated from the verified fixture walkthrough in `submission/screenshots/`.
- [x] Hosted database driver included; both PostgreSQL URL schemes load the portable pg8000 driver. SQLite migrations match model metadata.
- [x] Browser checks start isolated test servers automatically; CI includes browser integration checks.
- [x] Open-source MIT `LICENSE`, `.gitignore`, `.env.example`, `README.md`, 10 `docs/*.md`, CI workflows, and Render deployment config created.

## Requires User Credentials / Manual External Action
- [x] Live Gemini intent extraction verified with user approval: the synthetic headphones request returned the correct $100 budget and SKU in `LIVE_AI` mode. Full live shopping-agent and generated-attack runs remain separate from this smoke check.
- [ ] Supply `PAYPAL_CLIENT_ID`, `PAYPAL_CLIENT_SECRET`, and `PAYPAL_WEBHOOK_ID` in `.env` and complete at least one live PayPal Sandbox buyer approval & capture transaction.
- [ ] Publish the final local changes and make `https://github.com/Gowtham07-learn/PayPal_Hackathon` public. GitHub reports this repository is currently private; the connected account lacks repository administration permission.
- [ ] Record & upload YouTube demonstration video (< 3 minutes) following `submission/DEMO_SCRIPT.md`.
- [ ] Take screenshots per `submission/SCREENSHOT_CHECKLIST.md` and submit final entry on Devpost before **November 12, 2026 at 12:00 PM PST / November 13, 2026 at 1:30 AM IST**.
