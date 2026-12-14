#!/usr/bin/env python3
"""Fail-closed Q2 readiness preflight; never starts Q2 or fits a model.

With no acquisition receipt, assess the frozen Q0/Q1 metadata blockers. With a
receipt, require a valid candidate_for_q2_review or candidate_for_q3_review and
passed provenance, rights, identity, culture, linkage, and molecular gates.
Observation contents are never parsed; the receipt validator may stream files
only for byte counts and hashes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from validate_acquisition_receipt import load_receipt, validate_receipt

Q2_REQUIRED_GATES = (
    "provenance_integrity",
    "intended_use_rights",
    "exact_biological_identity",
    "culture_context_match",
    "replicate_linkage",
    "molecular_evidence",
)
CANDIDATE_LABELS = {"candidate_for_q2_review", "candidate_for_q3_review"}
METADATA_FILES = (
    "source-ledger.json",
    "rights-receipt.json",
    "variant-context-ledger.json",
    "public-evidence-search.json",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return value


def blocker(code: str, message: str, action: str, evidence: list[str]) -> dict[str, Any]:
    return {
        "code": code,
        "message": message,
        "required_action": action,
        "evidence_references": evidence,
    }


def current_package_blockers(package: Path) -> list[dict[str, Any]]:
    rights = load_json(package / "rights-receipt.json")
    contexts = load_json(package / "variant-context-ledger.json")
    blockers = [
        blocker(
            "completed_acquisition_receipt_missing",
            "No completed acquisition receipt was supplied for Q2 preflight.",
            "Supply a completed, hash-bound acquisition receipt in a new release directory.",
            ["acquisition-receipt-template.json"],
        )
    ]
    if rights.get("overall_status") != "permitted":
        blockers.append(
            blocker(
                "intended_use_rights_unresolved",
                "Derivative-model/training permission is unresolved and fails closed.",
                "Obtain explicit storage, processing, and derivative-model/training permission for every acquired artifact class, or supply separately rights-cleared primary evidence.",
                ["rights-receipt.json:overall_status", "rights-receipt.json:article_and_supplement"],
            )
        )
    clone_identity = contexts.get("reference_and_variant_identity", {}).get("complete_assayed_clone_identity", {})
    engineering = contexts.get("engineering_and_authentication", {})
    if clone_identity.get("state") != "exact" or engineering.get("exact_clone_to_assay_mapping") != "resolved":
        blockers.append(
            blocker(
                "exact_clone_identity_unresolved",
                "Complete assayed clone haplotypes and exact clone-to-assay mapping are unavailable.",
                "Supply complete target/control sequence and haplotype records, phasing/zygosity, background edits, authentication, mycoplasma results, and exact clone-to-assay mapping.",
                [
                    "variant-context-ledger.json:reference_and_variant_identity.complete_assayed_clone_identity",
                    "variant-context-ledger.json:engineering_and_authentication",
                ],
            )
        )
    preferred = contexts.get("preferred_context", {})
    if preferred.get("identity_state") != "exact":
        blockers.append(
            blocker(
                "preferred_context_not_exact",
                "The preferred endogenous MCF-10A V777L/control context is only partially resolved.",
                "Resolve the exact target and matched targeted-WT control contexts without substituting overexpression, double-knock-in, MCF7, or treated arms.",
                ["variant-context-ledger.json:preferred_context"],
            )
        )
    if "unavailable" in str(preferred.get("molecular_endpoint", "")).lower():
        blockers.append(
            blocker(
                "raw_molecular_replicates_unavailable",
                "Raw replicate pY1248 and total-HER2 measurements are unavailable.",
                "Supply uncropped images, complete lane maps, raw densitometry numerator/denominator, loading control, antibody lots, exposure/saturation metadata, controls, replicate identities, and uncertainty.",
                ["variant-context-ledger.json:preferred_context.molecular_endpoint", "rights-receipt.json:numeric_observation_files"],
            )
        )
    if preferred.get("sister_well_linkage") != "resolved":
        blockers.append(
            blocker(
                "sister_well_linkage_unresolved",
                "Nominal cell-line and condition agreement does not establish molecular-to-cellular sister-well linkage.",
                "Supply batch, clone, culture, plate, well, sister-well, technical-replicate, randomized-layout, and actual-time linkage records.",
                ["variant-context-ledger.json:preferred_context.sister_well_linkage", "variant-context-ledger.json:preferred_context.same_context_linkage"],
            )
        )
    return blockers


def receipt_blockers(receipt_path: Path, workspace: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    receipt = load_receipt(receipt_path)
    validation = validate_receipt(receipt, receipt_path, workspace)
    blockers: list[dict[str, Any]] = []
    if not validation["valid"]:
        blockers.append(
            blocker(
                "acquisition_receipt_invalid",
                "The completed receipt failed contract validation.",
                "Correct every receipt-validation error before Q2; do not weaken gates or synthesize missing observations.",
                [f"validation:{error['code']}" for error in validation.get("errors", [])],
            )
        )
    gates = {
        gate.get("gate_id"): gate.get("status")
        for gate in receipt.get("gate_results", [])
        if isinstance(gate, dict)
    }
    for gate_id in Q2_REQUIRED_GATES:
        if gates.get(gate_id) != "passed":
            blockers.append(
                blocker(
                    f"required_gate_not_passed:{gate_id}",
                    f"The required Q2 gate {gate_id} is not passed.",
                    "Supply evidence that passes this gate and revalidate the completed receipt.",
                    [f"gate_results:{gate_id}"],
                )
            )
    decision = receipt.get("acquisition_decision", {})
    if decision.get("acquisition_label") not in CANDIDATE_LABELS:
        blockers.append(
            blocker(
                "acquisition_label_not_candidate",
                "The acquisition decision is not a Q2/Q3 review candidate.",
                "Resolve the declared acquisition outcome; insufficient or rejected receipts do not authorize Q2.",
                ["acquisition_decision:acquisition_label"],
            )
        )
    summary = {
        "path": str(receipt_path.resolve()),
        "valid": validation["valid"],
        "checks_total": validation.get("checks_total"),
        "checks_failed": validation.get("checks_failed"),
        "errors": validation.get("errors", []),
        "acquisition_label": decision.get("acquisition_label"),
        "rate_evidence_label": decision.get("rate_evidence_label"),
        "read_only_verified": validation.get("read_only_verified"),
    }
    return blockers, summary


def run_preflight(workspace_root: str | Path, receipt_path: str | Path | None = None) -> dict[str, Any]:
    workspace = Path(workspace_root).resolve()
    package = workspace / "experiments" / "protein-tissue-assays" / "zabransky-2015-erbb2-q0q1"
    metadata_paths = [package / name for name in METADATA_FILES]
    before = {path: sha256(path) for path in metadata_paths if path.exists()}
    receipt_summary = None
    if receipt_path is None:
        blockers = current_package_blockers(package)
    else:
        blockers, receipt_summary = receipt_blockers(Path(receipt_path), workspace)
    after = {path: sha256(path) for path in before}
    public_search_path = package / "public-evidence-search.json"
    public_search = load_json(public_search_path) if public_search_path.exists() else None
    ready = not blockers
    return {
        "schema_version": "talos.q2.readiness-preflight.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": "ready_for_q2" if ready else "blocked",
        "ready_for_q2": ready,
        "readiness_meaning": "Eligible for a separately authorized Q2 measurement-qualification step only; not Q2 completion, fitting permission, biological validation, or clinical release.",
        "blockers": blockers,
        "blocker_count": len(blockers),
        "receipt_validation": receipt_summary,
        "public_evidence_search": public_search,
        "scientific_qualification": "unqualified",
        "eligible_for_activity_fit": False,
        "eligible_for_cell_rate_fit": False,
        "q2_started": False,
        "q3_started": False,
        "patient_genotype_verified": False,
        "ISPY1_transfer": "prohibited",
        "clinical_release": False,
        "observation_contents_parsed": False,
        "input_metadata_files_unchanged": before == after,
        "next_step": (
            "Separately authorize Q2, then qualify the declared pY1248/total-HER2 measurement model using the validated acquisition release."
            if ready
            else "Provide the missing real acquisition evidence and explicit rights, or authorize a documented evidence/rights request. Do not start Q2 from summaries, figures, synthetic fixtures, or imputed values."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace-root", default=str(Path.cwd()))
    parser.add_argument("--receipt", help="Optional completed acquisition receipt")
    parser.add_argument("--output", help="Optional JSON report path; otherwise stdout only")
    args = parser.parse_args()
    result = run_preflight(args.workspace_root, args.receipt)
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    # Zero means the preflight completed, not that Q2 is ready.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
