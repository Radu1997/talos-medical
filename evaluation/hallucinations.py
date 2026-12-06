"""Paper-inspired, donor-disjoint hallucination review and conformal factuality evaluation."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict
import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np

from onkorag.agent.plan import TreatmentPlan, PlanOption, careplan_to_text
from onkorag.core.config import Config
from onkorag.conformal.claims import ConformalClaimFilter
from onkorag.evaluation.experiment import build_experiment
from onkorag.encoders.patient import PatientEncoder
from onkorag.reporting.models import KeptClaim
from onkorag.rag.pubmed import load_pubmed_xml, PubMedPrefetch

CATEGORIES = {"pubmed", "inferred_pubmed", "non_pubmed", "hallucination"}
JUDGMENTS = {"reference", "alternative", "off_base"}
CHECKS = ("cancer_in_reference", "mutation_in_reference", "mtb_protocol_in_reference", "treatment_keyword_in_response")


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def _write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")


def _empty_output(path):
    path = Path(path)
    if path.exists() and any(path.iterdir()):
        raise ValueError("Study output directory must be empty; existing results are never overwritten")
    path.mkdir(parents=True, exist_ok=True)
    return path


def _select_cases(splits, max_cases, total_cases):
    if max_cases < 1 or total_cases < 2:
        raise ValueError("max_cases must be positive; total_cases must be at least 2")
    selected = []
    # Interleave held-out partitions so the total cap balances calibration and test.
    for i in range(max_cases):
        for split in ("claim_calibration", "test"):
            if i < len(splits[split]) and len(selected) < total_cases:
                row, bundle = splits[split][i]
                selected.append((split, row, bundle))
    return selected


def prepare_study(dataset, out, config_path, pubmed_path, *, mock=False, max_cases=100,
                  repeats=1, clinician_queries=None, total_cases=100, resume=False):
    """Freeze generations for review. Never invent labels or calibrate on test judgments."""
    if max_cases < 1 or repeats < 1 or total_cases < 2:
        raise ValueError("max_cases and repeats must be positive; total_cases must be at least 2")
    chunks = load_pubmed_xml(pubmed_path)
    cfg = Config.load(config_path)
    queries = json.loads(Path(clinician_queries).read_text(encoding="utf-8")) if clinician_queries else None
    if queries is not None and (not isinstance(queries, dict) or
            any(not isinstance(v, str) or not v.strip() for v in queries.values())):
        raise ValueError("Clinician queries must map case IDs to nonempty query strings")
    out = Path(out)
    checkpoint = out / "checkpoint.json"
    if resume:
        if not checkpoint.is_file():
            raise ValueError("No checkpoint to resume")
        if (out / "study.json").exists():
            raise ValueError("Study already completed; review its existing outputs")
    else:
        out = _empty_output(out)
    agent, manifest, splits = build_experiment(cfg, dataset, out / "audit.jsonl", mock=mock,
        claim_calibration=True, literature_chunks=chunks, extractive_only=False)
    selected = _select_cases(splits, max_cases, total_cases)
    if queries is not None and any(row["id"] not in queries for _, row, _ in selected):
        raise ValueError("Supply clinician queries for every selected calibration and test case")
    # Fingerprint software, evidence, inputs and settings; never serialize credentials.
    config = asdict(cfg)
    for section in [config["llm"], config["huggingface"], *config["patient_encoders"].values(),
                    *config["radiotherapy"].values(), *config["chemotherapy"].values()]:
        section.pop("api_key", None)
        section.pop("api_token", None)
    source = Path(__file__).parents[1]
    protocol = {"config": config, "mock": mock, "repeats": repeats, "clinician_queries": queries,
                "max_cases": max_cases, "total_cases": total_cases,
                "selected_cases": [[split, row["id"]] for split, row, _ in selected],
                "dataset_sha256": hashlib.sha256((Path(dataset) / "manifest.json").read_bytes()).hexdigest(),
                "pubmed_sha256": hashlib.sha256(Path(pubmed_path).read_bytes()).hexdigest(),
                "code_sha256": _digest({str(p.relative_to(source)): hashlib.sha256(p.read_bytes()).hexdigest()
                                        for p in sorted(source.rglob("*.py"))}),
                "score": agent.pipe.gen.scorer.identity, "calibration_unit": "source_donor",
                "claim_target": "unsupported by cited evidence OR fabricated reference",
                "scope": "synthesis claims; not all free-text fields or clinical correctness"}
    records = []
    pipeline_id = _digest(protocol)
    schedule = [(split, row["id"], arm, repeat) for split, row, _ in selected
                for arm in (["automatic", "clinician"] if queries is not None else ["automatic"])
                for repeat in range(repeats)]
    if resume:
        saved = json.loads(checkpoint.read_text(encoding="utf-8"))
        if saved["pipeline_id"] != pipeline_id:
            raise ValueError("Checkpoint settings, code, dataset or evidence changed; start a new study")
        records = saved["records"]
        if saved.get("records_sha256") != _digest(records):
            raise ValueError("Checkpoint records were modified")
        completed = [(r["split"], r["case_id"], r["arm"], r["repeat"]) for r in records]
        if completed != schedule[:len(records)] or len(records) > len(schedule):
            raise ValueError("Checkpoint does not match the selected case schedule")
        agent.pipe.cp.rng.bit_generator.state = saved["rng_state"]
        if mock and "mock_rng_state" in saved:
            agent.llm.rng.bit_generator.state = saved["mock_rng_state"]
    def save_checkpoint():
        data = {"pipeline_id": pipeline_id, "records": records, "records_sha256": _digest(records),
                "rng_state": agent.pipe.cp.rng.bit_generator.state}
        if mock and hasattr(agent.llm, "rng"):
            data["mock_rng_state"] = agent.llm.rng.bit_generator.state
        temporary = checkpoint.with_suffix(".tmp")
        _write(temporary, data)
        temporary.replace(checkpoint)
    if not resume:
        save_checkpoint()
    completed_count, position = len(records), 0
    for split, row, bundle in selected:
        for arm in (["automatic", "clinician"] if queries is not None else ["automatic"]):
            overrides = {agent.pseudo(row["id"]): queries[row["id"]]} if arm == "clinician" else None
            agent.prefetch = PubMedPrefetch(chunks, overrides)
            for repeat in range(repeats):
                position += 1
                if position <= completed_count:
                    continue
                plan = agent.run(bundle)
                raw = plan.to_dict()
                raw["claim_threshold"] = None  # uncalibrated abstention, represented as valid JSON
                records.append({"id": f"{split}-{len(records):05d}", "case_id": row["id"],
                    "donor_group": hashlib.sha256(row["source_id"].encode()).hexdigest(),
                    "split": split, "arm": arm, "repeat": repeat,
                    "patient_encoders": {e.adapter.modality: e.report(agent.pseudo(row["id"]))
                                   for e in agent.pipe.feat.encoders if isinstance(e, PatientEncoder)},
                    "plan": raw})
                save_checkpoint()
    study = {"schema_version": "hallucination-study/v1", "protocol": protocol,
             "pipeline_id": _digest(protocol), "records": records,
             "treatment_calibration_n": len(splits["calibration"]),
             "note": "Berman-inspired extension, not a replication; oBDS options remain treatment proxies."}
    digest = _digest(study)
    review = {"study_digest": digest, "records": []}
    for record in records:
        plan = record["plan"]
        refs = sorted({cid for c in plan["claim_candidates"] for cid in c["proposed_citations"]})
        review["records"].append({"id": record["id"], "reviewer": "", "response_judgment": None,
            "accuracy_checks": dict.fromkeys(CHECKS),
            "claims": [{"id": c["id"], "text": c["text"], "proposed_citations": c["proposed_citations"],
                        "supported": None} for c in plan["claim_candidates"]],
            "references": {cid: {"category": None, "relevant": None,
                                 "evidence": plan["evidence"].get(cid)} for cid in refs}})
    _write(out / "study.json", study)
    _write(out / "review.json", review)
    _write(out / "hallucination_metrics.json", {"status": "awaiting_independent_review",
        "hallucination_rate": None, "conformal_calibration_n": 0,
        "n_responses": len(records), "clinical_validation": False})
    return {"study": str(out / "study.json"), "review": str(out / "review.json"),
            "n_responses": len(records), "status": "awaiting_independent_review"}


def _indexed(rows, name):
    if not isinstance(rows, list) or any(not isinstance(r, dict) or not isinstance(r.get("id"), str)
            or re.fullmatch(r"[A-Za-z0-9_-]+", r["id"]) is None for r in rows):
        raise ValueError(f"Malformed {name}")
    result = {r["id"]: r for r in rows}
    if len(result) != len(rows):
        raise ValueError(f"Duplicate {name} IDs")
    return result


def _validate(study, reviews):
    if study.get("schema_version") != "hallucination-study/v1" or reviews.get("study_digest") != _digest(study):
        raise ValueError("Review belongs to a different or modified study")
    if study.get("pipeline_id") != _digest(study["protocol"]):
        raise ValueError("Study pipeline fingerprint mismatch")
    records, reviewed = _indexed(study["records"], "study"), _indexed(reviews["records"], "review")
    if set(records) != set(reviewed):
        raise ValueError("Every response, including empty/deferred responses, must be reviewed")
    groups = defaultdict(set)
    for rid, record in records.items():
        if record["split"] not in {"claim_calibration", "test"}:
            raise ValueError("Unknown study partition")
        groups[record["split"]].add(record["donor_group"])
        review = reviewed[rid]
        if not isinstance(review.get("reviewer"), str) or not review["reviewer"].strip():
            raise ValueError("Set reviewer on every response; automatic scores are not review labels")
        if review.get("response_judgment") not in JUDGMENTS | {None}:
            raise ValueError("Invalid clinician response judgment")
        if set(review.get("accuracy_checks", {})) != set(CHECKS) or any(
                v is not None and type(v) is not bool for v in review["accuracy_checks"].values()):
            raise ValueError("Accuracy checks must be boolean or null")
        claims = _indexed(record["plan"]["claim_candidates"], "candidate")
        annotations = _indexed(review.get("claims"), "claim annotation")
        if set(claims) != set(annotations) or any(type(a.get("supported")) is not bool for a in annotations.values()):
            raise ValueError("Every generated claim requires an explicit supported true/false review label")
        refs = {cid for c in claims.values() for cid in c["proposed_citations"]}
        if set(review.get("references", {})) != refs:
            raise ValueError("Reference reviews must match original, unfiltered citations")
        for ref in review["references"].values():
            if ref.get("category") not in CATEGORIES or (ref.get("relevant") is not None and type(ref["relevant"]) is not bool):
                raise ValueError("Review every reference; unresolved is not equivalent to hallucinated")
    if not groups["claim_calibration"] or not groups["test"] or groups["claim_calibration"] & groups["test"]:
        raise ValueError("Calibration and test donors must be nonempty and disjoint")
    return records, reviewed


def _supported(claim, review):
    ann = next(c for c in review["claims"] if c["id"] == claim["id"])
    return ann["supported"] and not any(review["references"][cid]["category"] == "hallucination"
                                        for cid in claim["proposed_citations"])


def _keep(claim, threshold):
    return bool(claim["eligible"] and claim["score"] > threshold and claim["citation_schema_valid"]
                and claim["citations"] and len(claim["citations"]) == len(claim["proposed_citations"]))


def evaluate_study(study_path, review_path, out, *, alpha=0.1):
    study = json.loads(Path(study_path).read_text(encoding="utf-8"))
    review = json.loads(Path(review_path).read_text(encoding="utf-8"))
    records, reviewed = _validate(study, review)
    groups = defaultdict(list)
    for rid, record in records.items():
        if record["split"] == "claim_calibration":
            groups[record["donor_group"]].extend((c["score"], _supported(c, reviewed[rid]))
                                                for c in record["plan"]["claim_candidates"] if c["eligible"])
    # One maximum per donor, including all repeated generations/arms. Empty donors
    # contribute -inf, rather than being selected out based on generation outcome.
    examples = [(np.array([s for s, _ in rows]), np.array([b for _, b in rows], dtype=bool))
                for rows in groups.values()]
    filt = ConformalClaimFilter(alpha).calibrate(examples)
    out = _empty_output(out)
    counts = Counter(dict.fromkeys(("responses", "generated_claims", "unsupported_generated_claims",
        "retained_claims", "unsupported_retained_claims", "empty_responses_after_filter"), 0))
    references = Counter()
    judgments = Counter()
    relevance = Counter()
    arms = defaultdict(Counter)
    accuracy_totals = []
    checks = {key: [] for key in CHECKS}
    bad_groups, nonempty_groups, test_groups = set(), set(), set()
    for rid, record in records.items():
        if record["split"] != "test":
            continue
        plan, rev = record["plan"], reviewed[rid]
        group = record["donor_group"]
        test_groups.add(group)
        counts["responses"] += 1
        arm = arms[record["arm"]]
        arm["responses"] += 1
        if rev["response_judgment"] is not None:
            judgments[rev["response_judgment"]] += 1
            arm["judgment_" + rev["response_judgment"]] += 1
        for key in CHECKS:
            if rev["accuracy_checks"][key] is not None:
                checks[key].append(rev["accuracy_checks"][key])
        if all(type(v) is bool for v in rev["accuracy_checks"].values()):
            accuracy_totals.append(sum(rev["accuracy_checks"].values()))
        references.update(v["category"] for v in rev["references"].values())
        for v in rev["references"].values():
            arm["reference_" + v["category"]] += 1
            if v["relevant"] is not None:
                relevance["relevant" if v["relevant"] else "not_relevant"] += 1
        candidates = plan["claim_candidates"]
        retained = []
        for c in candidates:
            supported = _supported(c, rev)
            counts["generated_claims"] += 1
            counts["unsupported_generated_claims"] += not supported
            arm["generated_claims"] += 1
            arm["unsupported_generated_claims"] += not supported
            if _keep(c, filt.tau):
                retained.append(c)
                counts["retained_claims"] += 1
                counts["unsupported_retained_claims"] += not supported
                arm["retained_claims"] += 1
                arm["unsupported_retained_claims"] += not supported
                nonempty_groups.add(group)
                if not supported:
                    bad_groups.add(group)
        counts["empty_responses_after_filter"] += not bool(retained)
        values = {**plan, "claim_threshold": filt.tau, "claim_mode": "conformal_reviewed",
                  "claims_dropped": len(candidates) - len(retained),
                  "guarantee": f"Marginal donor-level target: no unsupported retained synthesis claims with probability >= {1-alpha}. "
                               "Requires exchangeable donors, correct review labels and a fixed pipeline; not clinical correctness."}
        values["options"] = [PlanOption(o["therapy"], o["rank"], o["probability"],
            [KeptClaim(o["therapy"], c["text"], c["citations"], c["score"]) for c in retained if c["therapy"] == o["therapy"]],
            o["note"]) for o in plan["options"]]
        filtered = TreatmentPlan(**values)
        careplan = filtered.to_fhir()
        _write(out / f"{rid}-careplan.json", careplan)
        _write(out / f"{rid}-radiotherapy.json", filtered.radiotherapy)
        _write(out / f"{rid}-dose-uncertainty.json", filtered.radiotherapy.get("uncertainty", {}))
        _write(out / f"{rid}-chemotherapy.json", filtered.chemotherapy)
        _write(out / f"{rid}-drug-uncertainty.json", filtered.chemotherapy.get("uncertainty", {}))
        (out / f"{rid}-narrative.txt").write_text(careplan_to_text(careplan), encoding="utf-8")
        _write(out / f"{rid}-uncertainty.json", {"method": "donor_max_unsupported_score_split_conformal",
            "alpha": alpha, "n_calibration_donors": filt.n_calibration,
            "retained_claim_ids": [c["id"] for c in retained], "clinical_coverage_established": False,
            "pipeline_id": study["pipeline_id"], "scope": study["protocol"]["scope"],
            "treatment_prediction_set": plan["conformal_set"],
            "note": "Not a per-claim hallucination probability. Open questions/research notes are outside this claim filter."})
    def rate(num, den):
        return num / den if den else None
    result = {"status": "evaluated", "mock_generations": study["protocol"]["mock"],
        "pipeline_id": study["pipeline_id"], "study_digest": _digest(study),
        "method": "donor_max_unsupported_score_split_conformal", "alpha": alpha,
        "threshold": filt.tau if math.isfinite(filt.tau) else None,
        "threshold_kind": "finite" if math.isfinite(filt.tau) else ("positive_infinity" if filt.tau > 0 else "negative_infinity"),
        "n_calibration_donors": filt.n_calibration, "n_test_donors": len(test_groups),
        "counts": dict(counts), "reference_categories": dict(references),
        "reference_hallucination_rate": rate(references["hallucination"], sum(references.values())),
        "unsupported_generated_claim_rate": rate(counts["unsupported_generated_claims"], counts["generated_claims"]),
        "unsupported_retained_claim_rate": rate(counts["unsupported_retained_claims"], counts["retained_claims"]),
        "claim_retention_rate": rate(counts["retained_claims"], counts["generated_claims"]),
        "empirical_donor_any_unsupported_retained_rate": rate(len(bad_groups), len(test_groups)),
        "nonempty_donor_fraction": rate(len(nonempty_groups), len(test_groups)),
        "clinician_response_judgments": dict(judgments),
        "reference_relevance": dict(relevance),
        "by_query_arm": {k: dict(v) for k, v in arms.items()},
        "four_point_accuracy": {"n_fully_reviewed": len(accuracy_totals),
                                "mean": rate(sum(accuracy_totals), len(accuracy_totals))},
        "accuracy_checks": {k: {"n_reviewed": len(v), "fraction": rate(sum(v), len(v))} for k, v in checks.items()},
        "clinical_validation": False,
        "assumptions": ["Exchangeability at donor level, including repeated-query/arm protocol.",
                        "Generation, retrieval, scores and models fixed before claim calibration.",
                        "Independent accurate review labels; calibration and test donors disjoint.",
                        "Marginal guarantee does not imply conditional safety among nonempty outputs.",
                        "Threshold selected using calibration only; do not tune alpha using test results."]}
    _write(out / "hallucination_metrics.json", result)
    (out / "hallucination_metrics.txt").write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    return result
