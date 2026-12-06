"""Append-only JSONL audit trail (GDPR Art. 5(2) accountability, AI Act Art. 12 logging)."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path


class AuditLog:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def write(self, action: str, pseudonym: str, payload: object, **meta) -> None:
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()
        rec = {"ts": time.time(), "action": action, "pseudonym": pseudonym, "payload_sha256": digest, **meta}
        with self.path.open("a") as f:
            f.write(json.dumps(rec) + "\n")
