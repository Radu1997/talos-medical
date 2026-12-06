"""DSF-ready study proposals and verified study-result citation contracts.

Preparing a proposal is local. Submission requires a configured institutional endpoint,
approved protocol and consent/ethics metadata. Patient-level identifiers are rejected.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import json
import os
from typing import Any


@dataclass(frozen=True)
class StudyHypothesis:
    id: str
    question: str
    rationale: str
    population: dict[str, Any]
    exposure: str
    comparator: str
    outcomes: list[str]
    analysis_plan: str
    evidence_ids: list[str] = field(default_factory=list)
    exploratory: bool = True


@dataclass(frozen=True)
class StudyProtocol:
    protocol_id: str
    title: str
    hypotheses: list[StudyHypothesis]
    dataset_hash: str
    cohort_definition: dict[str, Any]
    inclusion_criteria: list[str]
    exclusion_criteria: list[str]
    privacy: dict[str, Any]
    ethics_approval_id: str | None = None
    dsf_project_id: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def build_study_protocol(*, title: str, hypotheses: list[StudyHypothesis], dataset: list[dict],
                          cohort_definition: dict, inclusion_criteria: list[str],
                          exclusion_criteria: list[str], ethics_approval_id: str | None = None,
                          dsf_project_id: str | None = None) -> StudyProtocol:
    """Hash a de-identified analysis table and create a reviewable study proposal."""
    forbidden = {"patient_id", "subject_id", "name", "birthdate", "address", "fhir_bundle", "identifier"}
    def contains_identifier(value):
        if isinstance(value, dict):
            return bool(forbidden.intersection(str(k).casefold() for k in value)) or any(contains_identifier(v) for v in value.values())
        if isinstance(value, list):
            return any(contains_identifier(v) for v in value)
        return False
    if contains_identifier(dataset):
        raise ValueError("Study submission data must be de-identified aggregate/analysis records")
    body = json.dumps(dataset, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    digest = hashlib.sha256(body.encode()).hexdigest()
    return StudyProtocol("dsf-" + digest[:16], title, hypotheses, digest, cohort_definition,
                         inclusion_criteria, exclusion_criteria,
                         {"identifiers_in_payload": False, "dataset_hash_algorithm": "sha256",
                          "requires_consent_and_ethics_review": True}, ethics_approval_id, dsf_project_id)


def validate_dsf_result(result: dict) -> dict:
    required = ("study_id", "title", "source_url", "result_date", "cohort_definition", "outcome",
                "estimate", "uncertainty_interval", "analysis", "protocol_id", "review_status")
    missing = [key for key in required if not result.get(key)]
    if missing:
        raise ValueError(f"DSF study result missing required provenance: {', '.join(missing)}")
    if result["review_status"] not in {"approved", "peer_reviewed"}:
        raise ValueError("Only approved or peer-reviewed DSF results can be cited in a careplan")
    return {"id": f"dsf:{result['study_id']}", "source": result["title"], "source_type": "clinical_study",
            "source_date": result["result_date"], "url": result["source_url"],
            "text": str(result["outcome"]), "estimate": result["estimate"],
            "uncertainty_interval": result["uncertainty_interval"], "analysis": result["analysis"],
            "cohort_definition": result["cohort_definition"], "protocol_id": result["protocol_id"],
            "review_status": result["review_status"], "clinical_guideline": False}


def load_dsf_results(path: str) -> list[dict]:
    """Load JSONL study results; reject unreviewed/incompletely sourced rows."""
    rows = []
    with open(path, encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                rows.append(validate_dsf_result(json.loads(line)))
            except (json.JSONDecodeError, ValueError) as exc:
                raise ValueError(f"Invalid DSF result on line {line_no}: {exc}") from exc
    return rows


def submit_protocol(protocol: StudyProtocol, *, endpoint: str | None = None, token_env: str = "ONKORAG_DSF_TOKEN",
                    timeout: float = 30.0, session=None):
    """Submit an approved proposal through an explicitly configured DSF adapter.

    `endpoint` must be the institution-provided submission URL. The local adapter sends a
    JSON protocol with Bearer auth; caller may inject a requests-compatible session for tests.
    """
    endpoint = endpoint or os.getenv("ONKORAG_DSF_ENDPOINT")
    token = os.getenv(token_env)
    if not endpoint:
        raise RuntimeError("Configure dsf.endpoint after obtaining the institutional DSF API endpoint")
    if not token:
        raise RuntimeError(f"Set {token_env} in a secrets store before submitting")
    if not protocol.ethics_approval_id or not protocol.dsf_project_id:
        raise RuntimeError("DSF submission requires ethics_approval_id and dsf_project_id")
    if timeout <= 0:
        raise ValueError("timeout must be positive")
    if session is None:
        import requests
        session = requests
    response = session.post(endpoint, json=protocol.to_dict(),
                            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                            timeout=timeout)
    if response.status_code < 200 or response.status_code >= 300:
        raise RuntimeError(f"DSF rejected the study protocol (HTTP {response.status_code})")
    try:
        payload = response.json()
    except (ValueError, AttributeError):
        raise RuntimeError("DSF returned an invalid JSON acknowledgement") from None
    if not isinstance(payload, dict):
        raise RuntimeError("DSF acknowledgement must be a JSON object")
    return {"submitted": True, "protocol_id": protocol.protocol_id,
            "dsf_response": payload, "dataset_hash": protocol.dataset_hash}


def submit_configured_protocol(protocol: StudyProtocol, config, *, session=None) -> dict:
    """Use Config.dsf settings; submission stays disabled by default."""
    dsf = config.dsf
    if not dsf.enabled:
        raise RuntimeError("DSF submission is disabled in configuration")
    return submit_protocol(protocol, endpoint=dsf.endpoint, token_env=dsf.api_token_env,
                           timeout=dsf.timeout, session=session)
