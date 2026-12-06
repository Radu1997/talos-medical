"""Hard block on sending patient-derived data to non-allow-listed hosts (GDPR Art. 5(1)(f), 32)."""
from __future__ import annotations

from urllib.parse import urlparse


class EgressBlocked(RuntimeError):
    pass


class EgressPolicy:
    def __init__(self, allowlist: list[str]):
        self.allow = {h.lower() for h in allowlist}

    def check(self, url: str) -> None:
        host = (urlparse(url).hostname or "").lower()
        if host not in self.allow:
            raise EgressBlocked(f"host '{host}' not in egress allowlist")
