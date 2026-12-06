"""MII broad-consent gate for SECONDARY use (training, calibration, similar-case retrieval).

Primary use (decision support for the patient's own treatment) has a different legal basis
(GDPR Art. 9(2)(h) + national/Land hospital law) and is NOT decided by this gate.
Deny by default.
"""
from __future__ import annotations

from datetime import date


class ConsentGate:
    def __init__(self, system: str, required_codes: list[str]):
        self.system = system
        self.required = set(required_codes)

    def _permitted_codes(self, consent: dict, today: date) -> set[str]:
        if consent.get("status") != "active":
            return set()
        out: set[str] = set()
        top = consent.get("provision", {})
        for prov in top.get("provision", []) + [top]:
            if prov.get("type") != "permit":
                continue
            period = prov.get("period", {})
            start, end = period.get("start"), period.get("end")
            if start and date.fromisoformat(start[:10]) > today:
                continue
            if end and date.fromisoformat(end[:10]) < today:
                continue
            for cc in prov.get("code", []):
                for c in cc.get("coding", []):
                    if c.get("system") == self.system:
                        out.add(c.get("code"))
        return out

    def allows_secondary_use(self, consents: list[dict], today: date | None = None) -> bool:
        today = today or date.today()
        granted: set[str] = set()
        for c in consents:
            granted |= self._permitted_codes(c, today)
        return self.required <= granted
