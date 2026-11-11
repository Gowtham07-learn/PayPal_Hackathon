# AI Usage & Honest Transparency

## How AI Models Are Used in the Application
1. **Intent Extraction**: Converts natural-language customer requests into a structured `ProposedPolicyDraft` JSON schema using Google Gemini (`gemini-3.8-flash` via `google-genai` `client.interactions.create` with `response_format`) or Groq. Crucially, the AI output is **never** trusted as customer authorization—it produces a `DRAFT` that requires explicit human review and HMAC signing.
2. **Shopping Agent Execution**: Uses model function calling across 5 narrow tools (`search_products`, `get_product_details`, `propose_cart`, `inspect_cart`, `request_checkout`) to inspect catalog items and synthetic merchant pages and propose a cart.
3. **Adversarial Attack Variant Generation**: Generates schema-validated synthetic prompt injections, fee labels, or cart mutation payloads scoped strictly to the local sandbox catalog.

## Where AI Is Intentionally NOT Used
- **Payment Authorization (`IntentGuard`)**: 100% deterministic Python logic using integer minor units and cryptographic HMAC verification. Even if a live LLM shopping agent falls for a prompt injection, IntentGuard deterministically blocks unauthorized checkouts.

## Fixture Mode Transparency
When `GEMINI_API_KEY` and `GROQ_API_KEY` are absent, the platform runs in **Fixture Mode** (`execution_mode="FIXTURE"`), explicitly badged across API responses, reports, and the UI so live model behavior is never misrepresented.
