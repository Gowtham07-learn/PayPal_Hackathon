# Deployment Guide

## Local Development (Recommended for Hackathon Judging)

Docker is **not** required for local development. Use `setup.ps1` / `start-dev.ps1` on Windows or `setup.sh` / `start-dev.sh` on macOS/Linux.

## Render Deployment Blueprint (`render.yaml`)

`render.yaml` defines:
1. **`intentshield-arena-backend`** (Python Web Service):
   - Build: `pip install -r requirements.txt`
   - Start: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Health Check: `/api/health`
   - Persistent Storage: Linked Render PostgreSQL database (`intentshield-arena-db`) via `DATABASE_URL` (avoiding ephemeral SQLite filesystem loss in hosted production).
2. **`intentshield-arena-frontend`** (Static Site):
   - Build: `npm install && npm run build`
   - Publish: `dist`
   - Set `VITE_API_BASE_URL` to the deployed HTTPS backend URL, and set `CORS_ORIGINS` on the backend to the deployed HTTPS frontend URL.

## Required Environment Variables for Hosted Deployment

- `DATABASE_URL` (PostgreSQL connection string)
- `INTENT_HMAC_SECRET` (auto-generated 32+ char secret)
- `CORS_ORIGINS` (HTTPS origin of frontend)
- `PAYPAL_ENVIRONMENT=sandbox` (strictly sandbox)
- `PAYPAL_CLIENT_ID`, `PAYPAL_CLIENT_SECRET`, `PAYPAL_WEBHOOK_ID` (from PayPal Developer Sandbox)
- `GEMINI_API_KEY` or `GROQ_API_KEY` (optional for `LIVE_AI`)
- `FRONTEND_URL` (HTTPS frontend URL)
- `PAYPAL_RETURN_URL` (HTTPS frontend URL followed by `/arena?paypal=return`)
- `PAYPAL_CANCEL_URL` (HTTPS frontend URL followed by `/arena?paypal=cancel`)

The backend includes the PostgreSQL driver and accepts both `postgres://` and `postgresql://` connection strings. Configure the PayPal return/cancel URLs explicitly; local defaults point to localhost. A hosted PostgreSQL instance and live provider credentials are required to verify a hosted deployment.

## Optional Docker Containers

`backend/Dockerfile` and `frontend/Dockerfile` (with `frontend/nginx.conf`) are provided for containerized deployments.
