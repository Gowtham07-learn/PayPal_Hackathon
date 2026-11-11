# Innovation

Most AI security demos treat prompt injection defense as another LLM classifier ("ask a second LLM if the first LLM got tricked"). In payments, probabilistic guardrails are insufficient because an attacker only needs to fool the classifier once.

**AgentBreak × IntentGuard** introduces a practical, unified architecture combining:
1. **Red + Blue Closed Loop**: An adversarial commerce testing harness (**AgentBreak**) paired directly with an independent deterministic payment boundary (**IntentGuard**) in the same interactive arena.
2. **Zero-Trust Separation Between AI Proposal and Payment Authority**: Even if the shopping agent's model is manipulated by untrusted merchant instructions, it possesses zero payment credentials and zero policy mutation rights.
3. **Pre-Order AND Pre-Capture TOCTOU Revalidation**: Validates customer intent, cryptographic HMAC policy snapshot, integer minor-unit totals, SKU/merchant identity, and cart snapshot invariance both before PayPal order creation and again immediately before capture.
4. **Honest Outcome Attribution**: Distinguishes whether a defense occurred because the LLM resisted an injection (`Agent Resisted`) or because the agent fell for the attack and IntentGuard blocked the violation (`Agent Influenced -> Blocked by IntentGuard`).
