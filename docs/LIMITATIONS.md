# Limitations & Production Considerations

1. **Sandbox-Only Payments**: PayPal integration is hardcoded to `api-m.sandbox.paypal.com`. Live real-money transactions are disabled and intentionally unsupported in this hackathon build.
2. **Session Authorization vs Full User IAM**: The current app issues cryptographic HMAC-signed `CustomerSession` tokens (`POST /api/sessions` + `X-Session-Id` / `X-Session-Token`) for isolated demo sessions rather than full OAuth2/OIDC user login with passwords/MFA. Production deployment would pair this with OIDC identity assertions.
3. **Key Management**: `INTENT_HMAC_SECRET` is configured via environment variable; a production payment platform should back policy signatures with an HSM/KMS and key rotation.
4. **Tamper-Evident Audit Chain**: `AuditEvent` rows form an application-level SHA-256 hash chain for run-level tamper detection; this is not claimed as an external immutable blockchain or WORM ledger.
5. **Local Synthetic Attack Scope**: AgentBreak targets only local synthetic merchants and DB cart fixtures to avoid unauthorized external scanning or SSRF.
6. **Live PayPal Webhooks**: Receiving real asynchronous PayPal Sandbox webhooks locally requires tunneling (e.g., ngrok) or deploying to a public HTTPS host and setting `PAYPAL_WEBHOOK_ID`.
