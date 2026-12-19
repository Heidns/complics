"""Optional Langfuse tracing over its public ingestion API (no SDK in the image).

Enabled when LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY are set. Sends one trace per
question, with retrieval and generation observations, after the response finishes.
Failures are logged and never affect the request.
"""

from __future__ import annotations

import os
import uuid
from datetime import UTC, datetime
from typing import Any

import httpx2 as httpx
import structlog

log = structlog.get_logger()


class Tracer:
    def __init__(self) -> None:
        self.public = os.environ.get("LANGFUSE_PUBLIC_KEY") or ""
        self.secret = os.environ.get("LANGFUSE_SECRET_KEY") or ""
        self.host = os.environ.get("LANGFUSE_HOST", "https://cloud.langfuse.com").rstrip("/")
        self.enabled = bool(self.public and self.secret)

    async def send(
        self, client: httpx.AsyncClient, request_id: str, question: str, result: dict[str, Any]
    ) -> None:
        if not self.enabled:
            return
        now = datetime.now(UTC).isoformat()
        trace_id = request_id
        done = result.get("done", {})
        batch = [
            {
                "id": str(uuid.uuid4()),
                "type": "trace-create",
                "timestamp": now,
                "body": {
                    "id": trace_id,
                    "name": "query",
                    "input": question,
                    "output": result.get("answer", ""),
                    "metadata": {k: done.get(k) for k in ("abstained", "abstain_reason")},
                },
            },
            {
                "id": str(uuid.uuid4()),
                "type": "span-create",
                "timestamp": now,
                "body": {
                    "id": str(uuid.uuid4()),
                    "traceId": trace_id,
                    "name": "retrieval",
                    "metadata": {
                        "retrieval_ms": done.get("retrieval_ms"),
                        "top_rerank_score": result.get("top_rerank_score"),
                        "passages": result.get("passage_ids", []),
                    },
                },
            },
            {
                "id": str(uuid.uuid4()),
                "type": "generation-create",
                "timestamp": now,
                "body": {
                    "id": str(uuid.uuid4()),
                    "traceId": trace_id,
                    "name": "answer",
                    "model": done.get("model"),
                    "usage": {
                        "input": done.get("prompt_tokens"),
                        "output": done.get("completion_tokens"),
                        "unit": "TOKENS",
                    },
                    "metadata": {
                        "provider": done.get("provider"),
                        "fallbacks": done.get("fallbacks"),
                        "first_sentence_ms": done.get("first_sentence_ms"),
                        "total_ms": done.get("total_ms"),
                        "sentences_held": done.get("sentences_held"),
                    },
                },
            },
        ]
        try:
            resp = await client.post(
                f"{self.host}/api/public/ingestion",
                json={"batch": batch},
                auth=(self.public, self.secret),
                timeout=10,
            )
            if resp.status_code >= 400:
                log.warning("langfuse_rejected", status=resp.status_code)
        except httpx.HTTPError as err:
            log.warning("langfuse_failed", error=type(err).__name__)
