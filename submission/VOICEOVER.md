# Clean Voiceover Transcript (Ready for Recording)

Autonomous AI shopping agents can search products and construct carts—but merchant pages are untrusted input. A hidden prompt injection, an unexpected checkout fee, or a silent SKU swap can trick an AI into spending money the customer never approved.

Meet AgentBreak × IntentGuard. AgentBreak attacks autonomous shopping agents using controlled commerce scenarios, while IntentGuard enforces the customer's independently approved rules before any PayPal Sandbox order can proceed.

First, the customer reviews and signs an immutable policy: Sony WH-CH720N headphones, max one hundred dollars, no extra items or subscriptions. When the agent proposes the legitimate ninety-dollar cart, IntentGuard passes every deterministic check and opens PayPal Sandbox checkout.

Now AgentBreak injects hidden override instructions into the product page. Even when the shopping agent is manipulated into proposing a two-hundred-ninety-nine-dollar upgrade and cable bundle, IntentGuard rejects the transaction deterministically with zero PayPal API calls.

Next, a compromised checkout endpoint tacks on an unapproved twenty-five-dollar handling fee, pushing the total to one hundred fifteen dollars. IntentGuard recomputes integer minor-unit totals server-side and blocks it before PayPal order creation.

What if an attacker swaps the headphones for a different SKU at the exact same ninety-dollar price? Price-only checks fail here—IntentGuard checks product ID, SKU, and merchant identity, blocking the swap immediately.

Returning to our legitimate ninety-dollar purchase, IntentGuard creates a PayPal Sandbox order, verifies the buyer's approval directly with PayPal, rechecks policy and cart integrity before capture, and completes the Sandbox payment.

Every run produces a SHA-256 chained audit trail and exportable JSON and PDF security reports. AgentBreak × IntentGuard: attack the agent, protect the payment.
