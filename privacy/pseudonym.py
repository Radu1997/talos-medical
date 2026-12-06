"""Keyed pseudonymisation. NOTE: pseudonymised data is still personal data (GDPR Recital 26)."""
from __future__ import annotations

import hashlib
import hmac
import os


class Pseudonymizer:
    def __init__(self, key: bytes):
        if len(key) < 32:
            raise ValueError("pseudonymisation key must be >= 32 bytes")
        self.key = key

    @classmethod
    def from_env(cls, var: str) -> "Pseudonymizer":
        val = os.environ.get(var)
        if not val:
            raise RuntimeError(f"set {var} (>=32 bytes, kept outside the repo, e.g. in a secrets store)")
        return cls(val.encode())

    def __call__(self, patient_id: str) -> str:
        return hmac.new(self.key, patient_id.encode(), hashlib.sha256).hexdigest()[:20]
