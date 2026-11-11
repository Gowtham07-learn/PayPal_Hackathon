# Final Submission Checklist

## Locally Verified & Code Complete
- [x] Backend FastAPI application starts cleanly and passes health check (`/api/health`).
- [x] SQLite database initializes via Alembic migrations and idempotent seed script (`6` product categories, `4` merchants, `7` P0/P1 attack scenarios).
- [x] Customer Intent Engine supports extraction, editing, versioning, HMAC-SHA256 signing, expiration, and reapproval.
- [x] Shopping Agent uses narrow schema-validated tools and cannot access PayPal secrets or policy approvals.
- [x] AgentBreak executes all 7 scenarios + AI-generated variants scoped to local synthetic merchants.
- [x] IntentGuard enforces deterministic integer minor-unit authorization before order creation and before capture.
- [x] PayPal Sandbox REST v2 client implemented (OAuth2, Orders v2 create/get/capture, `PayPal-Request-Id` idempotency, timeout reconciliation, webhook verification).
- [x] Frontend 7-page React + TypeScript application builds cleanly (`tsc -b && vite build`) with zero lint errors.
- [x] Automated tests executed and passing: backend `pytest`, frontend `vitest`, and browser `playwright` E2E.
- [x] Open-source MIT `LICENSE`, `.gitignore`, `.env.example`, `README.md`, 10 `docs/*.md`, CI workflows, and Render deployment config created.

## Requires User Credentials / Manual External Action
- [ ] Supply `GEMINI_API_KEY` (or `GROQ_API_KEY`) in `.env` and verify live AI model run in UI (labeled `LIVE AI`).
- [ ] Supply `PAYPAL_CLIENT_ID`, `PAYPAL_CLIENT_SECRET`, and `PAYPAL_WEBHOOK_ID` in `.env` and complete at least one live PayPal Sandbox buyer approval & capture transaction.
- [ ] Review repository contents and authorize pushing to public GitHub repository (`https://github.com/Gowtham07-learn/PayPal_Hackathon.git`).
- [ ] Record & upload YouTube demonstration video (< 3 minutes) following `submission/DEMO_SCRIPT.md`.
- [ ] Take screenshots per `submission/SCREENSHOT_CHECKLIST.md` and submit final entry on Devpost before **November 12, 2026 at 12:00 PM PST / November 13, 2026 at 1:30 AM IST**.
