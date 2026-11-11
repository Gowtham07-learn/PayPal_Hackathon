from __future__ import annotations

import asyncio
import json
import threading
from collections import defaultdict
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import compute_sha256_hex, redact_sensitive_dict
from app.models.domain import AuditEvent, utc_now


class RunStreamBroker:
    """In-process pub/sub broker pushing real AuditEvent payloads to SSE subscribers."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[tuple[asyncio.AbstractEventLoop, asyncio.Queue]]] = defaultdict(list)
        self._lock = threading.Lock()

    def subscribe(self, run_id: str, loop: asyncio.AbstractEventLoop) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue()
        with self._lock:
            self._subscribers[run_id].append((loop, queue))
        return queue

    def unsubscribe(self, run_id: str, queue: asyncio.Queue) -> None:
        with self._lock:
            subs = self._subscribers.get(run_id, [])
            self._subscribers[run_id] = [(lp, q) for lp, q in subs if q is not queue]
            if not self._subscribers[run_id]:
                self._subscribers.pop(run_id, None)

    def publish(self, run_id: str, payload: dict[str, Any]) -> None:
        with self._lock:
            subs = list(self._subscribers.get(run_id, []))
        for loop, queue in subs:
            if not loop.is_closed():
                loop.call_soon_threadsafe(queue.put_nowait, payload)


stream_broker = RunStreamBroker()


def append_audit_event(
    db: Session,
    *,
    actor: str,
    event_type: str,
    source: str,
    correlation_id: str,
    run_id: str | None = None,
    checkout_id: str | None = None,
    decision: str | None = None,
    reason_code: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditEvent:
    """
    Append an application-level audit event chained with SHA-256 over the previous event.
    Redacts any sensitive key patterns before persistence or streaming.
    """
    clean_details = redact_sensitive_dict(details or {})

    # Determine sequence number & previous hash
    if run_id:
        last_evt = db.execute(
            select(AuditEvent)
            .where(AuditEvent.run_id == run_id)
            .order_by(AuditEvent.sequence_num.desc())
            .limit(1)
        ).scalar_one_or_none()
        seq = (last_evt.sequence_num + 1) if last_evt else 1
        prev_hash = last_evt.event_hash if last_evt else "GENESIS"
    else:
        max_seq = db.execute(select(func.max(AuditEvent.sequence_num))).scalar() or 0
        seq = int(max_seq) + 1
        last_evt = db.execute(
            select(AuditEvent).order_by(AuditEvent.timestamp.desc()).limit(1)
        ).scalar_one_or_none()
        prev_hash = last_evt.event_hash if last_evt else "GENESIS"

    ts = utc_now()
    details_str = json.dumps(clean_details, sort_keys=True, ensure_ascii=True, default=str)
    hash_input = {
        "run_id": run_id,
        "checkout_id": checkout_id,
        "sequence_num": seq,
        "timestamp": ts.isoformat(),
        "actor": actor,
        "event_type": event_type,
        "source": source,
        "decision": decision,
        "reason_code": reason_code,
        "details_json": details_str,
        "correlation_id": correlation_id,
        "prev_hash": prev_hash,
    }
    event_hash = compute_sha256_hex(hash_input)

    evt = AuditEvent(
        run_id=run_id,
        checkout_id=checkout_id,
        sequence_num=seq,
        timestamp=ts,
        actor=actor,
        event_type=event_type,
        source=source,
        decision=decision,
        reason_code=reason_code,
        details_json=details_str,
        correlation_id=correlation_id,
        prev_hash=prev_hash,
        event_hash=event_hash,
    )
    db.add(evt)
    db.flush()

    if run_id:
        stream_broker.publish(
            run_id,
            {
                "id": evt.id,
                "run_id": evt.run_id,
                "checkout_id": evt.checkout_id,
                "sequence_num": evt.sequence_num,
                "timestamp": evt.timestamp.isoformat(),
                "actor": evt.actor,
                "event_type": evt.event_type,
                "source": evt.source,
                "decision": evt.decision,
                "reason_code": evt.reason_code,
                "details": clean_details,
                "correlation_id": evt.correlation_id,
                "prev_hash": evt.prev_hash,
                "event_hash": evt.event_hash,
            },
        )
    return evt


def verify_run_audit_chain(events: list[AuditEvent]) -> bool:
    """Verify the SHA-256 tamper-evident chain for a run's ordered audit events."""
    ordered = sorted(events, key=lambda e: e.sequence_num)
    expected_prev = "GENESIS"
    for evt in ordered:
        if evt.prev_hash != expected_prev:
            return False
        recomputed = compute_sha256_hex(
            {
                "run_id": evt.run_id,
                "checkout_id": evt.checkout_id,
                "sequence_num": evt.sequence_num,
                "timestamp": evt.timestamp.isoformat(),
                "actor": evt.actor,
                "event_type": evt.event_type,
                "source": evt.source,
                "decision": evt.decision,
                "reason_code": evt.reason_code,
                "details_json": evt.details_json,
                "correlation_id": evt.correlation_id,
                "prev_hash": evt.prev_hash,
            }
        )
        if recomputed != evt.event_hash:
            return False
        expected_prev = evt.event_hash
    return True
