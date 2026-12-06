"""Minimal Blaze client. Fetches one patient's compartment via $everything."""
from __future__ import annotations

import requests

from onkorag.privacy.egress import EgressPolicy


class FhirClient:
    def __init__(self, base_url: str, egress: EgressPolicy, session: requests.Session | None = None,
                 timeout: float = 30.0):
        egress.check(base_url)
        self.base_url = base_url.rstrip("/")
        self.s = session or requests.Session()
        self.timeout = timeout

    def patient_everything(self, patient_id: str) -> dict:
        url = f"{self.base_url}/Patient/{patient_id}/$everything"
        bundle = {"resourceType": "Bundle", "type": "searchset", "entry": []}
        while url:
            r = self.s.get(url, headers={"Accept": "application/fhir+json"}, timeout=self.timeout)
            r.raise_for_status()
            page = r.json()
            bundle["entry"] += page.get("entry", [])
            url = next((l["url"] for l in page.get("link", []) if l.get("relation") == "next"), None)
        return bundle

    def consents(self, patient_id: str) -> list[dict]:
        r = self.s.get(f"{self.base_url}/Consent", params={"patient": patient_id},
                       headers={"Accept": "application/fhir+json"}, timeout=self.timeout)
        r.raise_for_status()
        return [e["resource"] for e in r.json().get("entry", [])]
