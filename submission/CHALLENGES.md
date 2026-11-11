# Challenges We Faced

1. **Separating Probabilistic AI from Deterministic Money Movement**: Ensuring that an LLM shopping agent could realistically be tested against prompt injections while never granting it authority to modify customer budgets, bypass explicit review, or invoke PayPal endpoints directly.
2. **Preventing TOCTOU and Same-Price Substitutions**: A naive budget check misses a $90-for-$90 SKU swap (`SKU-SONY-720N -> SKU-GENERIC-ALT90`) or an $89 gray-market seller substitution (`$89 < $100`). We solved this with multi-check deterministic verification across `product_id`, `sku`, `merchant_id`, fee breakdowns, and pre-capture cart snapshots.
3. **Financial & Timestamp Precision**: Avoiding floating-point rounding drift by storing all amounts in integer minor units (cents) and converting via `Decimal` only at PayPal API serialization, plus handling naive/aware UTC timestamps consistently across SQLite and PostgreSQL.
4. **Honest Reporting Across Live AI vs Offline Fixtures**: Building clean provider abstractions (`gemini-3.8-flash`, Groq, and clearly labeled `FIXTURE MODE`) and accurately differentiating agent resistance from gate blocking.
5. **Cross-Platform Tooling Resilience**: Ensuring smooth execution across both Windows PowerShell (handling strict Application Control policies via `python -m` invocations and `@rollup/wasm-node`) and Linux/macOS CI runners.
