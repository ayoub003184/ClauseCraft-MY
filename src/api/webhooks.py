"""Completion and failure webhook dispatcher for asynchronous ClauseCraft-MY jobs."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

import httpx


class WebhookDispatcher:
    """Dispatches completion and failure webhook payloads with full delivery log."""

    def __init__(self, sender: Callable[[str, dict[str, Any]], int] | None = None) -> None:
        self._sender = sender
        self.deliveries: list[dict[str, Any]] = []

    def dispatch(
        self,
        webhook_url: str,
        event: str,
        job_id: str,
        resource_id: str | None,
        status: str,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload = {
            "event": event,  # e.g. 'job.completed' or 'job.failed'
            "job_id": job_id,
            "resource_id": resource_id,
            "status": status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "details": details or {},
        }
        record: dict[str, Any] = {
            "webhook_url": webhook_url,
            "payload": payload,
            "delivered": False,
            "http_status": None,
            "error": None,
        }
        try:
            if self._sender is not None:
                code = self._sender(webhook_url, payload)
                record["http_status"] = code
                record["delivered"] = 200 <= code < 300
            elif webhook_url.startswith("mock://"):
                record["http_status"] = 200
                record["delivered"] = True
            else:
                resp = httpx.post(webhook_url, json=payload, timeout=5.0)
                record["http_status"] = resp.status_code
                record["delivered"] = 200 <= resp.status_code < 300
        except Exception as exc:  # pragma: no cover - network failure capture
            record["error"] = str(exc)

        self.deliveries.append(record)
        return record
