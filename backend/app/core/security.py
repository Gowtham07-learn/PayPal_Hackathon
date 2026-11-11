from __future__ import annotations

import hashlib
import hmac
import json
import threading
import time
from collections import defaultdict, deque
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.core.config import get_settings

SENSITIVE_KEY_FRAGMENTS = (
    "secret",
    "token",
    "password",
    "authorization",
    "client_secret",
    "api_key",
    "signature",
    "payer_id",
)


def canonical_json(data: Any) -> str:
    """Serialize data deterministically for cryptographic hashing and HMAC signatures."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True, default=str)


def compute_policy_hmac(policy_snapshot: dict[str, Any], secret: str | None = None) -> str:
    """Compute an HMAC-SHA256 digest over an approved customer intent policy snapshot."""
    resolved_secret = secret or get_settings().intent_hmac_secret
    payload = canonical_json(policy_snapshot).encode("utf-8")
    return hmac.new(resolved_secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def verify_policy_hmac(
    policy_snapshot: dict[str, Any],
    provided_hmac: str,
    secret: str | None = None,
) -> bool:
    """Verify policy snapshot integrity using constant-time comparison."""
    if not provided_hmac:
        return False
    expected = compute_policy_hmac(policy_snapshot, secret=secret)
    return hmac.compare_digest(expected, provided_hmac)


def compute_session_token(session_id: str, secret: str | None = None) -> str:
    """Compute a domain-separated HMAC-SHA256 bearer token bound to a server-issued session_id."""
    resolved_secret = secret or get_settings().intent_hmac_secret
    payload = f"session:{session_id}".encode("utf-8")
    return hmac.new(resolved_secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def verify_session_token(
    session_id: str | None,
    provided_token: str | None,
    secret: str | None = None,
) -> bool:
    """Verify that a caller possesses a valid server-issued session token."""
    if not session_id or not provided_token:
        return False
    expected = compute_session_token(session_id, secret=secret)
    return hmac.compare_digest(expected, provided_token.strip())


def compute_sha256_hex(data: Any) -> str:
    """Compute deterministic SHA-256 hex digest for tamper-evident audit chaining."""
    return hashlib.sha256(canonical_json(data).encode("utf-8")).hexdigest()


def minor_units_to_decimal_str(minor_units: int, currency: str = "USD") -> str:
    """Convert integer minor units (e.g. cents) to exact PayPal decimal string without floats."""
    zero_decimal_currencies = {"JPY", "KRW", "VND"}
    if currency.upper() in zero_decimal_currencies:
        return str(int(minor_units))
    value = (Decimal(int(minor_units)) / Decimal(100)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return format(value, "f")


def decimal_str_to_minor_units(amount_str: str, currency: str = "USD") -> int:
    """Parse a decimal currency string to integer minor units safely."""
    zero_decimal_currencies = {"JPY", "KRW", "VND"}
    dec = Decimal(str(amount_str).strip())
    if currency.upper() in zero_decimal_currencies:
        return int(dec.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    cents = (dec * Decimal(100)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(cents)


def redact_sensitive_dict(data: Any) -> Any:
    """Recursively redact sensitive keys so credentials never appear in logs or audit events."""
    if isinstance(data, dict):
        sanitized: dict[str, Any] = {}
        for key, value in data.items():
            lower_key = str(key).lower()
            if any(frag in lower_key for frag in SENSITIVE_KEY_FRAGMENTS):
                sanitized[key] = "***REDACTED***"
            else:
                sanitized[key] = redact_sensitive_dict(value)
        return sanitized
    if isinstance(data, list):
        return [redact_sensitive_dict(item) for item in data]
    return data


def mask_email(email: str | None) -> str | None:
    if not email or "@" not in email:
        return None
    local, domain = email.split("@", 1)
    prefix = local[:2] if len(local) >= 2 else local[:1]
    return f"{prefix}***@{domain}"


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding window rate limiter for expensive AI endpoints."""

    def __init__(self, max_requests: int = 30, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                return False
            bucket.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


ai_rate_limiter = SlidingWindowRateLimiter(
    max_requests=get_settings().ai_rate_limit_per_minute,
    window_seconds=60,
)
