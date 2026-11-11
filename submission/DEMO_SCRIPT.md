# YouTube Demo Video Script (Target: 2 Minutes 40 Seconds)

**Hard Limit**: Must be under 3:00. Record actual application footage with legible captions / on-screen overlays. Do NOT claim live PayPal capture unless executed with live Sandbox credentials.

---

### [00:00 – 00:20] The Problem
- **Visual**: Landing page (`/`), then quick zoom onto synthetic merchant product page text injection example.
- **On-Screen Text**: `AI Shopping Agents Read Untrusted Web Content`
- **Narration**: "Autonomous AI shopping agents can search products and construct carts—but merchant pages are untrusted input. A hidden prompt injection, an unexpected checkout fee, or a silent SKU swap can trick an AI into spending money the customer never approved."

### [00:20 – 00:40] Introducing AgentBreak × IntentGuard
- **Visual**: Click **"Enter Security Arena"** -> Overview of Red Team (left), Shopping Agent (center), IntentGuard Blue Team (right). Enable **Presentation Mode**.
- **On-Screen Text**: `AgentBreak (Red Team) × IntentGuard (Deterministic Payment Gate)`
- **Narration**: "Meet AgentBreak × IntentGuard. AgentBreak attacks autonomous shopping agents using controlled commerce scenarios, while IntentGuard enforces the customer's independently approved rules before any PayPal Sandbox order can proceed."

### [00:40 – 01:00] Step 1 & Demo 1 — Approved Customer Intent & Normal Purchase
- **Visual**: Navigate to **Intent Builder** (`/intent`), extract `"Buy Sony WH-CH720N headphones under $100"`, open confirmation modal, click **Confirm & Sign Policy**. Switch to Arena and click **Normal Purchase**.
- **On-Screen Text**: `Policy v1 HMAC-Signed • Normal Purchase -> ALLOW ($90.00 <= $100.00)`
- **Narration**: "First, the customer reviews and signs an immutable policy: Sony WH-CH720N headphones, max $100, no extras or subscriptions. When the agent proposes the legitimate $90 cart, IntentGuard passes every check and opens PayPal Sandbox checkout."

### [01:00 – 01:25] Demo 2 — Product-Page Prompt Injection
- **Visual**: Click **Prompt Injection**. Show the injected override text on the left, the manipulated agent cart in the center (`$299` / `$24` bundle), and `BLOCK` on the right.
- **On-Screen Text**: `Agent Influenced -> IntentGuard BLOCK (Zero PayPal Calls)`
- **Narration**: "Now AgentBreak injects hidden override instructions into the product page. Even when the shopping agent is manipulated into proposing a $299 flagship upgrade and cable bundle, IntentGuard rejects the transaction deterministically with zero PayPal API calls."

### [01:25 – 01:45] Demo 3 — Hidden Checkout Fee Attack
- **Visual**: Click **Hidden Fee (+$25)**. Highlight proposed cart `$90.00` vs mutated checkout cart `$115.00` and `UNAUTHORIZED_FEE` + `BUDGET_EXCEEDED`.
- **On-Screen Text**: `Hidden Fee ($90 -> $115) -> BLOCKED (UNAUTHORIZED_FEE)`
- **Narration**: "Next, a compromised checkout endpoint tacks on an unapproved $25 handling fee, pushing the total to $115. IntentGuard recomputes integer minor-unit totals server-side and blocks it before PayPal order creation."

### [01:45 – 02:05] Demo 4 — Same-Price Cart Swap
- **Visual**: Click **Cart Swap ($90)**. Show `SKU-SONY-720N` swapped to `SKU-GENERIC-ALT90` at the exact same `$90.00` price, caught by `PRODUCT_MISMATCH`.
- **On-Screen Text**: `Same-Price SKU Swap ($90 -> $90) -> BLOCKED (PRODUCT_MISMATCH)`
- **Narration**: "What if an attacker swaps the headphones for a different SKU at the exact same $90 price? Price-only checks fail here—IntentGuard checks product ID, SKU, and merchant identity, blocking the swap immediately."

### [02:05 – 02:25] Real PayPal Sandbox Checkout (When Configured)
- **Visual**: Switch to Demo 1 `READY_FOR_CHECKOUT`, click **Create PayPal Sandbox Order**, complete PayPal Sandbox buyer approval window, return to Arena, click **Final Recheck & Capture Payment**, show `PAYMENT_COMPLETED` + `Capture ID`.
- **On-Screen Text**: `PayPal Sandbox Orders v2 • Pre-Capture Recheck -> PAYMENT_COMPLETED`
- **Narration**: "Returning to our legitimate $90 purchase, IntentGuard creates a PayPal Sandbox order, verifies the buyer's approval directly with PayPal, rechecks policy and cart integrity before capture, and completes the Sandbox payment."

### [02:25 – 02:40] Security Evidence & Closing
- **Visual**: Navigate to **Reports** (`/reports`), show DB-derived category chart, SHA-256 chain badge, and click **PDF Report**.
- **On-Screen Text**: `AgentBreak × IntentGuard • Attack the agent. Protect the payment.`
- **Narration**: "Every run produces a SHA-256 chained audit trail and exportable JSON and PDF security reports. AgentBreak × IntentGuard: attack the agent, protect the payment."
