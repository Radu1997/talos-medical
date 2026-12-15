"""Single-patient FHIR -> draft CarePlan (FHIR/text) and separate uncertainty.

An explicit reference dataset is required; no synthetic training data is generated
implicitly. This entrypoint fits/calibrates the existing research classifier on
that dataset's train/calibration partitions, then processes the supplied patient.
"""
from copy import deepcopy
import argparse
from onkorag.core.artifacts import file_sha256
import json
import os
from pathlib import Path
import re

from onkorag.agent.core import strip_labels
from onkorag.core.config import Config
from onkorag.data.synthetic import load_dataset
from onkorag.data.spatial_mri.contract import ContractError
from onkorag.data.spatial_mri.patient_evidence import load_json_receipt, validate_manifest
from onkorag.evaluation.experiment import build_experiment, uncertainty_report
from onkorag.fhir.parser import parse_bundle
from onkorag.fhir.mtb_careplan_contract import make_envelope
from onkorag.privacy.pseudonym import Pseudonymizer
from onkorag.rag.pubmed import load_pubmed_xml, PubMedPrefetch
from onkorag.workflows.careplan import finalize_careplan
from onkorag.clinical.patient_state import build_patient_state
from onkorag.clinical.eligibility import evaluate_and_rank
from onkorag.research.studies import load_dsf_results
from onkorag.clinical.estimability import build_estimability_report, report_text
from onkorag.workflows.patient_spatial_evidence import (
    attach_shadow_report, integration_error_report, resolve_case,
)


def validate_patient_bundle(bundle):
    """Input boundary checks, not a complete FHIR/profile validator."""
    if not isinstance(bundle, dict) or bundle.get("resourceType") != "Bundle":
        raise ValueError("Input must be a FHIR Bundle")
    entries = bundle.get("entry")
    if not isinstance(entries, list) or not entries:
        raise ValueError("FHIR Bundle must contain resources")
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("resource"), dict):
            raise ValueError("Each Bundle entry must contain a resource")
    patients = [e for e in entries if e["resource"].get("resourceType") == "Patient"]
    if len(patients) != 1:
        raise ValueError("Exactly one Patient resource is required")
    pid = patients[0]["resource"].get("id")
    if not isinstance(pid, str) or not re.fullmatch(r"[A-Za-z0-9\-.]{1,64}", pid):
        raise ValueError("Patient requires a valid FHIR resource id")
    refs = {"Patient/" + pid, "#" + pid}
    if patients[0].get("fullUrl"):
        refs.add(patients[0]["fullUrl"])
    for entry in entries:
        resource = entry["resource"]
        for field in ("subject", "patient"):
            subject = resource.get(field)
            if subject is not None and (not isinstance(subject, dict) or subject.get("reference") not in refs):
                raise ValueError("Bundle contains an unresolved or different patient reference")
    case = parse_bundle(strip_labels(bundle), "validation-only")
    if not case.icd10 or case.entity == "UNK":
        raise ValueError("Bundle requires a supported primary tumour diagnosis; check MII profiles and ICD coding")
    return pid


def plan_patient(bundle, *, reference_dataset, config=None, config_path=None,
                 evidence_path=None, pubmed_path=None, mock=False, source_donor_id=None,
                 audit_path=None, dsf_results_path=None, execution_journal_path=None,
                 molecular_evidence_manifest=None, molecular_evidence_sha256=None, molecular_mode="shadow"):
    """Return careplan_fhir, careplan_text, uncertainty and workflow research results.

`bundle` can be a parsed dict or a JSON file path. The supplied patient is never
added to training/calibration. Known donor overlap is rejected before API calls.
Live inference requires the configured private pseudonymisation environment key.
"""
    if config is not None and config_path is not None:
        raise ValueError("Supply config or config_path, not both")
    bundle = json.loads(Path(bundle).read_text(encoding="utf-8")) if isinstance(bundle, (str, Path)) else deepcopy(bundle)
    from onkorag.research.execution_journal import ExecutionJournal, new_run_id
    journal = ExecutionJournal(execution_journal_path) if execution_journal_path else None
    run_id = new_run_id() if journal else None
    execute = (lambda name, fn: journal.run(run_id, name, fn)) if journal else (lambda name, fn: fn())
    pid = execute("validate_bundle", lambda: validate_patient_bundle(bundle))
    cfg = config or Config.load(config_path)
    pseudo = (Pseudonymizer(b"onkorag-offline-patient-entrypoint-test-key") if mock
              else Pseudonymizer.from_env(cfg.privacy.pseudonym_key_env))
    manifest, splits = load_dataset(reference_dataset)
    fitted_rows = [row for split in ("train", "calibration") for row, _ in splits[split]]
    known_ids = {r[k] for r in fitted_rows for k in ("id", "source_id")}
    if pid in known_ids or (source_donor_id is not None and source_donor_id in known_ids):
        raise ValueError("Patient overlaps the reference training/calibration donors")
    chunks = load_pubmed_xml(pubmed_path) if pubmed_path else None
    audit = Path(audit_path or cfg.privacy.audit_log)
    audit.parent.mkdir(parents=True, exist_ok=True)
    agent, manifest, _ = build_experiment(cfg, reference_dataset, audit, mock=mock,
        evidence_path=evidence_path, literature_chunks=chunks, pseudonymizer=pseudo)
    if chunks is not None:
        agent.prefetch = PubMedPrefetch(chunks)
    patient_state = execute("patient_state", lambda: build_patient_state(bundle).to_dict())
    plan = execute("rag_careplan", lambda: agent.run(bundle))
    evidence_options = []
    for key, value in plan.evidence.items():
        if value.get("source_type") not in {"guideline", "clinical_study", "observed_treatment"}:
            continue
        for option in plan.options:
            codes = set(option.therapy.split("+"))
            if not codes.intersection(value.get("therapy_codes", [])):
                continue
            evidence_options.append({"id": f"{key}::{option.therapy}", "source_id": key,
                "therapy": option.therapy, **value,
                "evidence_quality": value.get("evidence_quality") or
                ("high" if value.get("evidence_level") in {"1", "A", "I"} else "moderate")})
    therapy_eligibility = evaluate_and_rank(evidence_options, patient_state)
    ranked_therapies = list(dict.fromkeys(x["therapy"] for x in therapy_eligibility["eligible_ranking"]))
    rank_by_therapy = {therapy: i for i, therapy in enumerate(ranked_therapies, 1)}
    if ranked_therapies:
        plan.options = [option for option in plan.options if option.therapy in rank_by_therapy]
        plan.options.sort(key=lambda option: rank_by_therapy[option.therapy])
        for option in plan.options:
            option.rank = rank_by_therapy[option.therapy]
    else:
        plan.options = []
        plan.status = "defer"
        plan.defer_reason = "No therapy option has structured, source-quoted eligibility criteria with all required patient findings met."
        questions = []
        for item in therapy_eligibility["options"]:
            if item.get("status") != "unknown":
                continue
            if item.get("criteria"):
                questions.extend(f"Eligibility unknown for {item.get('therapy')}: {criterion.get('reason')}"
                                 for criterion in item["criteria"] if criterion.get("status") == "unknown")
            else:
                questions.append(f"Eligibility unknown for {item.get('therapy')}: {item.get('reason')}")
        plan.open_questions.extend(sorted(set(questions)))
    therapy_eligibility["eligible_therapy_ranking"] = ranked_therapies
    careplan = plan.to_fhir()
    dsf_results = load_dsf_results(str(dsf_results_path)) if dsf_results_path else []
    for result in dsf_results:
        # Study findings are citable as cohort results, never as individualized advice.
        careplan["note"].append({"text": (f"DSF study result [{result['id']}] ({result['source_date']}; "
            f"{result['url']}): {result['text']} Estimate: {result['estimate']}; interval: "
            f"{result['uncertainty_interval']}. Cohort: {result['cohort_definition']}. "
            "Population-level study evidence; not an individualized treatment recommendation.")})
    if not evidence_path and not pubmed_path:
        careplan["note"].append({"text": "Evidence is limited to reference-cohort received-treatment statistics; no clinical literature was supplied."})
    treatment = uncertainty_report(agent, plan, manifest, mock=mock)
    treatment["clinical_therapy_eligibility"] = {
        "status": "eligible_options_available" if ranked_therapies else "abstain",
        "eligible_therapy_ranking": ranked_therapies,
        "calibration": therapy_eligibility["calibration"],
        "clinical_release": False,
        "note": "Classifier conformal coverage applies to received-treatment labels and does not establish therapy eligibility or benefit."}
    claims = treatment.pop("claims")
    treatment["scope"] = "single-patient research inference using the explicitly configured reference dataset"
    treatment["assumptions"] = [
        "Reference calibration and this patient must be exchangeable; this is not established by accepting a FHIR Bundle.",
        "Treatment labels are received-treatment proxies, not evidence of patient benefit.",
        "No known training/calibration donor overlap; undisclosed source identity cannot be checked."]
    treatment["source_donor_identity_supplied"] = source_donor_id is not None
    uncertainty = {"treatment": treatment, "claims": claims,
        "radiotherapy": {"status": plan.radiotherapy.get("status", "not_run"),
                         "estimation": plan.radiotherapy.get("uncertainty", {})},
        "chemotherapy": {"status": plan.chemotherapy.get("status", "not_run"),
                         "estimation": plan.chemotherapy.get("uncertainty", {})},
        "reference_dataset_sha256": file_sha256(Path(reference_dataset) / "manifest.json"),
        "model_initialization": "fit train partition and calibrate calibration partition; supplied patient excluded",
        "clinical_coverage_established": False, "clinical_release": False, "mock": mock}
    composed = finalize_careplan(careplan, uncertainty, llm=agent.llm, mock=mock)
    field_audit = make_envelope(careplan, bundle)
    # Preserve the LLM's field-by-field decision record alongside the profile
    # conformance report, including exact quotations and per-field missing reasons.
    field_audit["field_completion"] = plan.field_results
    uncertainty["heatmap"] = composed["uncertainty_heatmap"]
    result = {**composed, "uncertainty": uncertainty,
              "careplan_field_report": field_audit,
              "workflows": {"radiotherapy": plan.radiotherapy, "chemotherapy": plan.chemotherapy,
                            "patient_state": patient_state,
                            "therapy_eligibility": therapy_eligibility,
                            "research_study_proposals": {**(plan.research_studies or {}),
                                "status": (plan.research_studies or {}).get("status", "disabled"),
                                "hypothesis_seeds": plan.research_studies.get("field_seeds", []) if plan.research_studies else [],
                                "protocols": [s.get("protocol") for s in plan.research_studies.get("studies", [])] if plan.research_studies else [],
                                "verified_results": dsf_results,
                                "note": "Synthetic cohort emulation is descriptive research only; the local study API requires no API key. DSF studies are not submitted by this workflow."},
                            "patient_encoder": uncertainty.get("patient_encoders", []),
                            "rag_agent": {"model": uncertainty.get("providers", {}).get("rag"),
                                          "status": plan.status},
                            "conformal_uncertainty": uncertainty["heatmap"]}}
    result["workflows"]["dosing_and_survival_requirements"] = build_estimability_report(bundle, decision_date=patient_state["decision_date"])
    if molecular_evidence_manifest is not None:
        try:
            if molecular_mode != "shadow" or not molecular_evidence_sha256:
                raise ContractError("invalid_molecular_evidence_configuration")
            manifest_path = Path(molecular_evidence_manifest)
            if manifest_path.stat().st_size > 1_000_000:
                raise ContractError("molecular_manifest_too_large")
            molecular = load_json_receipt(manifest_path.parent, manifest_path.name, molecular_evidence_sha256)
            # The CLI hash anchors the exact bytes; the internal canonical root is
            # then verified separately, so file formatting cannot change identity.
            canonical_root = molecular.get("manifest_sha256")
            molecular = validate_manifest(molecular, expected_manifest_sha256=canonical_root)
            case = resolve_case(bundle, molecular, patient_state["decision_date"])
            attach_shadow_report(result, molecular, case, expected_manifest_sha256=canonical_root)
        except (ContractError, OSError, ValueError, json.JSONDecodeError) as error:
            result["workflows"]["spatial_molecular_research"] = integration_error_report(error)
    if journal:
        result["execution_trace"] = {"run_id": run_id, "evaluation": journal.evaluate(run_id)}
    json.dumps(result, allow_nan=False)  # enforce a portable JSON result, including small-calibration cases
    return result


def add_arguments(parser):
    parser.add_argument("--bundle", required=True, help="Single-patient MII FHIR Bundle JSON")
    parser.add_argument("--dataset", required=True, help="Explicit reference dataset with manifest/train/calibration/test splits")
    parser.add_argument("--config", default="config/local.toml")
    parser.add_argument("--pubmed", help="Frozen PubMed XML snapshot")
    parser.add_argument("--evidence", help="Curated evidence JSONL")
    parser.add_argument("--dsf-results", help="Reviewed DSF study result JSONL to cite as population-level evidence")
    parser.add_argument("--molecular-evidence-manifest", help="Bounded offline spatial/molecular shadow manifest")
    parser.add_argument("--molecular-evidence-sha256", help="Externally anchored SHA-256 of the complete manifest bytes")
    parser.add_argument("--source-donor-id", help="Original donor ID for reference-data overlap checks")
    parser.add_argument("--mock", action="store_true", help="Offline test; no provider calls")
    parser.add_argument("--harness-db", help="Private SQLite run database; contains sensitive care-plan results")
    parser.add_argument("--harness-run-id", help="Stable run ID, required with --harness-db")
    parser.add_argument("--harness-retry", action="store_true", help="Retry an interrupted or failed run after confirming the previous worker has stopped")
    parser.add_argument("--out", help="Empty output directory; omit to return all results as JSON on stdout")


def run_args(args):
    bundle = json.loads(Path(args.bundle).read_text(encoding="utf-8"))
    validate_patient_bundle(bundle)
    output = Path(args.out) if args.out else None
    if output:
        if output.exists() and (not output.is_dir() or any(output.iterdir())):
            raise ValueError("Output directory must be empty; existing results are not overwritten")
        output.mkdir(parents=True, exist_ok=True)
    def execute_plan():
        return plan_patient(bundle, reference_dataset=args.dataset, config_path=args.config,
            pubmed_path=args.pubmed, evidence_path=args.evidence, mock=args.mock,
            source_donor_id=args.source_donor_id, audit_path=output / "audit.jsonl" if output else None,
            dsf_results_path=args.dsf_results, execution_journal_path=args.harness_db,
            molecular_evidence_manifest=args.molecular_evidence_manifest,
            molecular_evidence_sha256=args.molecular_evidence_sha256)
    if args.harness_db:
        from onkorag.research.careplan_harness import CareplanHarness
        if not args.harness_run_id:
            raise ValueError("--harness-run-id is required with --harness-db")
        secret = os.environ.get("ONKORAG_HARNESS_KEY", "").encode()
        harness = CareplanHarness(args.harness_db, secret)
        # Bind the checkpoint to every dataset file, explicit evidence/config, and
        # Python source so a changed input cannot silently reuse an old result.
        dataset = Path(args.dataset).resolve()
        files = sorted(p for p in dataset.rglob("*") if p.is_file())
        source = Path(__file__).resolve().parents[1]
        files.extend(sorted(p for p in source.rglob("*.py") if p.is_file()))
        for path in (args.config, args.pubmed, args.evidence, args.dsf_results, args.molecular_evidence_manifest):
            if path: files.append(Path(path).resolve())
        inputs = {"bundle": bundle, "dataset": str(dataset), "files": [(str(p),file_sha256(p)) for p in files],
                  "mock": args.mock, "source_donor_id": args.source_donor_id,
                  "molecular_evidence_sha256": args.molecular_evidence_sha256}
        if args.harness_retry:
            harness.release_for_retry(args.harness_run_id, inputs, acknowledge_unknown_external_outcome=True)
        job = harness.run(inputs, execute_plan, run_id=args.harness_run_id)
        result = job["result"]
        result["execution_harness"] = {**harness.inspect(job["run_id"]), "reused": job["reused"]}
    else:
        if args.harness_run_id or args.harness_retry:
            raise ValueError("--harness-run-id and --harness-retry require --harness-db")
        result = execute_plan()
    if output:
        if "execution_harness" in result:
            with (output / "execution-harness.json").open("x", encoding="utf-8") as f:
                json.dump(result["execution_harness"], f, indent=2, ensure_ascii=False, allow_nan=False)
        requirements = result["workflows"]["dosing_and_survival_requirements"]
        with (output / "dosing-survival-requirements.json").open("x", encoding="utf-8") as f:
            json.dump(requirements, f, indent=2, ensure_ascii=False, allow_nan=False)
        with (output / "dosing-survival-requirements.txt").open("x", encoding="utf-8") as f:
            f.write(report_text(requirements))
        for name, value in (("careplan.fhir.json", result["careplan_fhir"]),
                            ("careplan.fields.json", result["careplan_field_report"]),
                            ("uncertainty.json", result["uncertainty"]), ("workflows.json", result["workflows"])):
            with (output / name).open("x", encoding="utf-8") as f:
                json.dump(value, f, indent=2, ensure_ascii=False, allow_nan=False)
        if result["careplan_fhir_de"] is not None:
            with (output / "careplan.de.fhir.json").open("x", encoding="utf-8") as f:
                json.dump(result["careplan_fhir_de"], f, indent=2, ensure_ascii=False, allow_nan=False)
        with (output / "careplan.txt").open("x", encoding="utf-8") as f:
            f.write(result["careplan_text"])
        with (output / "careplan.de.txt").open("x", encoding="utf-8") as f:
            f.write(result["careplan_text_de"] or "German translation skipped in mock mode.\n")
        with (output / "narrative.en.txt").open("x", encoding="utf-8") as f:
            f.write(result["narrative_en"]["text"])
        with (output / "narrative.de.txt").open("x", encoding="utf-8") as f:
            f.write(result["narrative_de"] or "German translation skipped in mock mode.\n")
        with (output / "uncertainty-heatmap.html").open("x", encoding="utf-8") as f:
            f.write(result["uncertainty_heatmap"]["html"])
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    add_arguments(parser)
    args = parser.parse_args(argv)
    result = run_args(args)
    print(json.dumps({"output": str(Path(args.out).resolve()), "status": result["uncertainty"]["treatment"]["status"]}
                     if args.out else result, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
