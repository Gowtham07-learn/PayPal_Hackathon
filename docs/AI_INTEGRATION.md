# AI Integration

AgentBreak × IntentGuard implements a clean provider abstraction (`backend/app/integrations/ai/`) supporting real LLMs and a transparently labeled offline deterministic fixture mode.

## Supported Providers

1. **Google Gemini (`GeminiAIProvider`)**:
   - Uses the official `google-genai` SDK (`>=2.30.1`) Interactions API (`client.interactions.create`).
   - Default model: `gemini-3.8-flash` (configurable via `GEMINI_MODEL`).
   - Uses strict JSON schema enforcement (`response_format` + `response_mime_type="application/json"`) for intent extraction and attack variant generation, and `function_call` / `function_result` multi-turn interaction steps for the Shopping Agent.
2. **Groq (`GroqAIProvider`)**:
   - Uses `httpx` against Groq's OpenAI-compatible Chat Completions API (`https://api.groq.com/openai/v1/chat/completions`), default model `llama-3.3-70b-versatile`.
3. **Deterministic Fixture Mode (`FixtureAIProvider`)**:
   - Activated automatically when `AI_PROVIDER=fixture`, `use_ai=false`, or no live API key is configured.
   - Explicitly reports `execution_mode="FIXTURE"` and `provider_name="fixture"` in API responses, database records, reports, and UI badges. Never masquerades as live AI.

## Where AI Is Used (and Where It Is NOT)

- **Used For**:
  1. Parsing natural-language customer shopping requests into a *proposed* policy draft (`DRAFT` only—requires explicit human approval).
  2. Shopping Agent catalog search, product page inspection, and cart proposal.
  3. AgentBreak adversarial attack variant generation.
- **Explicitly Excluded From**:
  - Approving or increasing customer budgets.
  - Evaluating final payment authorization (IntentGuard is 100% deterministic Python logic).
  - Creating or capturing PayPal Sandbox orders.
