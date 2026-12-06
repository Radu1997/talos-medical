"""Fail-closed synthetic protein-variant scenarios for longitudinal research.

These helpers never turn a synthetic scenario into a patient observation.  They
validate public reference identities and a locally reproducible one-residue
mutant, then provide deterministic cohort assignment for simulation only.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any
from urllib.parse import urlparse


POLICY_VERSION = "synthetic-protein-scenario-v1"
_AMINO_ACIDS = frozenset("ACDEFGHIKLMNPQRSTVWY")
_REFSEQ_TRANSCRIPT = re.compile(r"^N[MR]_[0-9]+\.[1-9][0-9]*$")
_REFSEQ_PROTEIN = re.compile(r"^NP_[0-9]+\.[1-9][0-9]*$")
_ENSEMBL_TRANSCRIPT = re.compile(r"^ENST[0-9]+\.[1-9][0-9]*$")
_UNIPROT = re.compile(r"^[A-Z0-9]{6,10}$")
_SOURCE_HOSTS = frozenset(
    {
        "www.ncbi.nlm.nih.gov",
        "www.ensembl.org",
        "www.uniprot.org",
    }
)


def _text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError(f"{field} must be a nonempty trimmed string")
    return value


def _sha256(sequence: str) -> str:
    return hashlib.sha256(sequence.encode("ascii")).hexdigest()


def _identity(value: Any, pattern: re.Pattern[str], field: str) -> str:
    identity = _text(value, field)
    if pattern.fullmatch(identity) is None:
        raise ValueError(f"{field} must be an explicitly versioned supported identity")
    return identity


def validate_synthetic_scenario(candidate: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize one explicitly synthetic monomer scenario."""

    if not isinstance(candidate, dict):
        raise ValueError("candidate must be a dictionary")
    if candidate.get("observed") is not False:
        raise ValueError("synthetic scenario must be explicitly non-observed")
    if candidate.get("patient_specific") is not False:
        raise ValueError("synthetic scenario must not be patient-specific")

    gene = _text(candidate.get("gene"), "gene")
    if not gene.isascii() or gene.upper() != gene or not gene.replace("-", "").isalnum():
        raise ValueError("gene must be an uppercase ASCII symbol")
    transcript = _identity(candidate.get("refseq_transcript"), _REFSEQ_TRANSCRIPT, "refseq_transcript")
    protein = _identity(candidate.get("refseq_protein"), _REFSEQ_PROTEIN, "refseq_protein")
    ensembl = _identity(candidate.get("ensembl_transcript"), _ENSEMBL_TRANSCRIPT, "ensembl_transcript")
    uniprot = _identity(candidate.get("uniprot"), _UNIPROT, "uniprot")

    reference = _text(candidate.get("reference_sequence"), "reference_sequence")
    mutant = _text(candidate.get("mutant_sequence"), "mutant_sequence")
    if not 20 <= len(reference) <= 5000 or set(reference) - _AMINO_ACIDS:
        raise ValueError("reference_sequence must contain 20-5000 standard amino acids")
    if len(mutant) != len(reference) or set(mutant) - _AMINO_ACIDS:
        raise ValueError("mutant_sequence must be a same-length standard amino-acid sequence")

    mutation = candidate.get("mutation")
    if not isinstance(mutation, dict):
        raise ValueError("mutation must be a dictionary")
    residue = mutation.get("residue")
    if isinstance(residue, bool) or not isinstance(residue, int) or not 1 <= residue <= len(reference):
        raise ValueError("mutation residue must be a positive in-range integer")
    before = _text(mutation.get("reference"), "mutation reference")
    after = _text(mutation.get("alternate"), "mutation alternate")
    if len(before) != 1 or len(after) != 1 or before not in _AMINO_ACIDS or after not in _AMINO_ACIDS:
        raise ValueError("mutation must use one-letter standard amino acids")
    if before == after or reference[residue - 1] != before or mutant[residue - 1] != after:
        raise ValueError("mutation identity does not match the supplied sequences")
    differences = [index for index, pair in enumerate(zip(reference, mutant)) if pair[0] != pair[1]]
    if differences != [residue - 1]:
        raise ValueError("scenario must contain exactly one protein substitution")
    label = f"{before}{residue}{after}"
    if mutation.get("label") != label:
        raise ValueError("mutation label must exactly match residue identity")

    sources = candidate.get("evidence_sources")
    if not isinstance(sources, list) or not sources:
        raise ValueError("at least one public evidence source is required")
    normalized_sources: list[str] = []
    for source in sources:
        url = _text(source, "evidence source")
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.hostname not in _SOURCE_HOSTS:
            raise ValueError("evidence sources must be approved public HTTPS references")
        if url not in normalized_sources:
            normalized_sources.append(url)

    job_id = _text(candidate.get("job_id"), "job_id")
    if re.fullmatch(r"[0-9a-f]{24}", job_id) is None:
        raise ValueError("job_id must be a 24-character lowercase hexadecimal identifier")
    boltz_input = _text(candidate.get("boltz_input"), "boltz_input")
    fold_artifact = _text(candidate.get("fold_artifact"), "fold_artifact")
    expected_prefix = f"data/mutant-fold-jobs/{job_id}/"
    if not boltz_input.startswith(expected_prefix) or not fold_artifact.startswith(expected_prefix):
        raise ValueError("artifact paths must be scoped to the exact completed fold job")

    scenario_id = "synthetic:" + hashlib.sha256(
        (POLICY_VERSION + "|" + transcript + "|" + protein + "|" + label + "|" + _sha256(mutant)).encode("ascii")
    ).hexdigest()[:24]
    return {
        "scenario_id": scenario_id,
        "policy_version": POLICY_VERSION,
        "scenario_kind": "synthetic_single_protein_substitution",
        "observed": False,
        "patient_specific": False,
        "complete_patient_haplotype": False,
        "gene": gene,
        "reference_identity": {
            "refseq_transcript": transcript,
            "refseq_protein": protein,
            "ensembl_transcript": ensembl,
            "uniprot": uniprot,
        },
        "mutation": {"residue": residue, "reference": before, "alternate": after, "label": label},
        "reference_sequence_sha256": _sha256(reference),
        "mutant_sequence_sha256": _sha256(mutant),
        "mutant_sequence": mutant,
        "boltz_payload": {
            "version": 1,
            "sequences": [{"protein": {"id": "A", "sequence": mutant, "msa": "empty"}}],
        },
        "completed_fold": {
            "job_id": job_id,
            "input": boltz_input,
            "artifact": fold_artifact,
        },
        "evidence_sources": normalized_sources,
        "interpretation": (
            "Explicitly synthetic research scenario; the variant was not observed in this patient. "
            "It is not a patient haplotype, diagnosis, treatment indication, or clinical claim."
        ),
    }


def scenario_index_record(scenario: dict[str, Any]) -> dict[str, Any]:
    """Return metadata safe for a cohort index, excluding protein sequences."""

    forbidden = {"mutant_sequence", "boltz_payload"}
    if not isinstance(scenario, dict) or forbidden - set(scenario):
        raise ValueError("scenario must be a validated scenario")
    return {key: value for key, value in scenario.items() if key not in forbidden}


def assign_synthetic_scenario(case_id: str, scenarios: list[dict[str, Any]]) -> dict[str, Any]:
    """Select a validated scenario reproducibly without implying observation."""

    case = _text(case_id, "case_id")
    if not isinstance(scenarios, list) or not scenarios:
        raise ValueError("at least one validated synthetic scenario is required")
    by_id: dict[str, dict[str, Any]] = {}
    for scenario in scenarios:
        if not isinstance(scenario, dict) or scenario.get("policy_version") != POLICY_VERSION:
            raise ValueError("all scenarios must be validated by the current policy")
        scenario_id = _text(scenario.get("scenario_id"), "scenario_id")
        if scenario.get("observed") is not False or scenario.get("patient_specific") is not False:
            raise ValueError("scenario assignment cannot use observed or patient-specific evidence")
        if scenario_id in by_id:
            raise ValueError("duplicate scenario_id")
        by_id[scenario_id] = scenario
    ordered = [by_id[key] for key in sorted(by_id)]
    digest = hashlib.sha256((POLICY_VERSION + "|" + case).encode("utf-8")).digest()
    selected = ordered[int.from_bytes(digest[:8], "big") % len(ordered)]
    return {
        "case_id": case,
        "policy_version": POLICY_VERSION,
        "scenario_id": selected["scenario_id"],
        "basis": "explicitly_synthetic_unobserved_variant",
        "observed": False,
        "patient_specific": False,
        "job_id": selected["completed_fold"]["job_id"],
        "interpretation": selected["interpretation"],
    }
