# Screenshot Checklist (for Devpost Gallery)

Capture high-resolution screenshots (`1440×900` or `1920×1080`) of the running application:

Screenshots 01–07 are now available in `submission/screenshots/`, captured from the tested fixture walkthrough. They show `FIXTURE MODE` and `Sandbox Credentials Required`. Screenshot 03 demonstrates authorization and readiness for checkout; it does not show a completed PayPal payment. Screenshot 08 still requires credentials and buyer approval.

1. **01-landing-hero.png**: Landing Page (`/`) showing the tagline, two engines overview, and live status badges (`LIVE AI` / `FIXTURE MODE` & `PAYPAL SANDBOX READY`).
2. **02-intent-builder-approved.png**: Intent Builder (`/intent`) showing the natural-language request, extracted policy constraints, and green `APPROVED & HMAC-Signed` badge.
3. **03-arena-normal-purchase.png**: Security Arena (`/arena`) showing Demo 1 (`ALLOW`, `READY_FOR_CHECKOUT`, and PayPal Sandbox order creation/capture).
4. **04-arena-prompt-injection-blocked.png**: Security Arena (`/arena`) showing the untrusted product-page injection on the left, manipulated agent cart in the center, and `IntentGuard BLOCK` on the right.
5. **05-arena-hidden-fee-blocked.png**: Security Arena (`/arena`) showing `$90 -> $115` cart diff (`UNAUTHORIZED_FEE` + `BUDGET_EXCEEDED`) with `Zero PayPal Calls Executed`.
6. **06-arena-cart-swap-blocked.png**: Security Arena (`/arena`) showing `SKU-SONY-720N -> SKU-GENERIC-ALT90` at `$90.00` caught by `PRODUCT_MISMATCH`.
7. **07-reports-analytics-pdf.png**: Security Reports (`/reports`) showing DB-derived Recharts bar chart, SHA-256 chain verified badge, and JSON/PDF export buttons.
8. **08-paypal-sandbox-receipt.png**: Captured PayPal Sandbox Order ID & Capture ID (`PAYMENT_COMPLETED`, `SANDBOX_VERIFIED`) after live Sandbox buyer approval.
