"""CH-triggered computational drug discovery; never synthesis or prescribing.

Dedicated services implement onkorag.chemo/v1, not a native HF/BioNeMo API.
Only validated omics and protocol fields leave the process, never the FHIR bundle.
"""

from copy import deepcopy
import json
import math
from pathlib import Path
from urllib.parse import urlparse

import numpy as np

from onkorag.conformal.split import conformal_quantile
from onkorag.encoders.patient import validate_inputs
from onkorag.privacy.egress import EgressPolicy, EgressBlocked
from onkorag.integrations.http import post_json, ProviderError
from onkorag.integrations.contracts import digest, asset, text, fields, number


def fraction(value):
    if number(value) > 1:
        raise ValueError("Assay viability must be a fraction in [0,1]")
    return float(value)


def validate_omics(omics):
    if (
        not isinstance(omics, dict)
        or not omics
        or set(omics) - {"genomics", "transcriptomics", "proteomics", "single_cell_transcriptomics"}
    ):
        raise ValueError("Supply supported measured omics")
    result = {}
    for modality, data in omics.items():
        if modality == "single_cell_transcriptomics":
            from onkorag.integrations.omics import validate_cells

            validate_cells(data)
            result[modality] = deepcopy(data)
            continue
        if modality == "genomics":
            result[modality] = validate_inputs("genomics", data, ".")
            continue
        key = "gene_ids" if modality == "transcriptomics" else "protein_ids"
        fields(data, {key, "values", "units"})
        allowed = {"TPM", "log1p_TPM"} if modality == "transcriptomics" else {"normalized_abundance"}
        ids, values = data[key], data["values"]
        if (
            data["units"] not in allowed
            or not isinstance(ids, list)
            or not 1 <= len(ids) <= 100000
            or any(not isinstance(i, str) or not i.strip() for i in ids)
            or len(set(ids)) != len(ids)
            or not isinstance(values, list)
            or len(values) != len(ids)
        ):
            raise ValueError("Invalid omics identifiers, shape or units")
        for value in values:
            number(value)
        result[modality] = deepcopy(data)
    return result


def chemo_pipeline_id(cfg, assay_protocol_id):
    if cfg.chemo_native.enabled:
        from onkorag.integrations.drug_models import native_pipeline_id

        return native_pipeline_id(cfg, assay_protocol_id)
    return digest(
        {
            "schema": "onkorag.chemo/v1",
            "assay_protocol_id": assay_protocol_id,
            "services": {
                s: {k: getattr(cfg.chemotherapy[s], k) for k in ("endpoint", "model", "revision")}
                for s in ("design", "response")
            },
            "max_candidates": cfg.chemo_care.max_candidates,
            "implementation": digest(Path(__file__).read_text(encoding="utf-8")),
            "omics_validation": digest(
                (Path(__file__).parents[1] / "encoders/patient.py").read_text(encoding="utf-8")
            ),
            "contracts": digest(
                (Path(__file__).parents[1] / "integrations/contracts.py").read_text(encoding="utf-8")
            ),
        }
    )


class ResponseConformal:
    """Max error across each donor's complete generated candidate set; assay coverage only."""

    def __init__(self, path, pipeline_id, alpha, max_candidates):
        if not 0 < alpha < 1:
            raise ValueError("Invalid response alpha")
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data.get("schema_version") != "chemo-calibration/v1" or data.get("pipeline_id") != pipeline_id:
            raise ValueError("Calibration pipeline mismatch")
        self.alpha, self.donors = alpha, set()
        training = data["training_donor_ids"]
        if not isinstance(training, list) or any(not isinstance(x, str) or not x.strip() for x in training):
            raise ValueError("Declare training donors")
        self.training = set(training)
        records, scores = data["records"], []
        if not isinstance(records, list) or not records:
            raise ValueError("Independent experimental references required")
        for row in records:
            donor = text(row["donor_id"])
            if donor in self.donors or donor in self.training:
                raise ValueError("Calibration donors overlap")
            text(row["review_id"])
            if row["reference_kind"] != "experimental_assay" or row["complete_candidate_set"] is not True:
                raise ValueError("All generated candidates require independently reviewed assay references")
            predictions, references = row["predictions"], row["references"]
            if (
                not isinstance(predictions, dict)
                or not isinstance(references, dict)
                or set(predictions) != set(references)
                or not 1 <= len(predictions) <= max_candidates
            ):
                raise ValueError("Candidate reference mismatch")
            scores.append(max(abs(fraction(v) - fraction(references[k])) for k, v in predictions.items()))
            self.donors.add(donor)
        self.q = conformal_quantile(np.array(scores), alpha)

    def check_donor(self, donor):
        if donor in self.donors or donor in self.training:
            raise ValueError("Inference donor overlaps calibration/training")

    def intervals(self, predictions, donor):
        self.check_donor(donor)
        finite = math.isfinite(self.q)
        return {
            "status": "assay_calibrated" if finite else "insufficient_calibration",
            "method": "donor_max_absolute_candidate_assay_error_split_conformal",
            "alpha": self.alpha,
            "target_simultaneous_coverage": 1 - self.alpha,
            "n_calibration_donors": len(self.donors),
            "radius": self.q if finite else None,
            "units": "viability_fraction",
            "intervals": {
                k: [max(0.0, fraction(v) - self.q), min(1.0, fraction(v) + self.q)]
                for k, v in predictions.items()
            }
            if finite
            else None,
            "clinical_efficacy_established": False,
            "hallucination_free": False,
            "assumptions": [
                "Exchangeable donors and complete candidate sets from the frozen discovery/response workflow.",
                "Independent accurate assays using the same protocol; no tuning on calibration donors.",
                "Marginal assay coverage does not establish safety, synthesis feasibility or patient benefit.",
            ],
        }


class ChemoCare:
    def __init__(self, cfg, offline=False):
        self.cfg, self.offline, self.cache = cfg, offline, {}

    def apply(self, plan, patient_id):
        base = {"clinical_release": False, "physically_synthesized": False}
        if plan.status != "draft" or not any("CH" in o.therapy.split("+") for o in plan.options):
            return {**base, "status": "not_indicated"}
        if self.offline:
            return {**base, "status": "offline_skipped"}
        if not self.cfg.chemo_care.inputs_file:
            return {**base, "status": "blocked_missing_omics_inputs"}
        try:
            rows = json.loads(Path(self.cfg.chemo_care.inputs_file).read_text(encoding="utf-8"))
            if not isinstance(rows, dict):
                raise ValueError("Manifest must map patient IDs to research inputs")
            if patient_id not in rows:
                return {**base, "status": "blocked_missing_patient_omics"}
            return self.run(rows[patient_id])
        except (
            ValueError,
            TypeError,
            KeyError,
            OSError,
            AttributeError,
            ImportError,
            ProviderError,
            EgressBlocked,
        ):
            return {
                **base,
                "status": "blocked_chemo_validation_or_service_error",
                "message": "Check omics, service contracts and independent assay calibration.",
            }

    def run_with_bundle(self, row, bundle, careplan, *, allow_public_lookup=False):
        """Opt-in molecular annotation before the existing native drug workflow.

        Public services receive gene names, drug names and variant coordinates.
        The sequence is used only when the reviewed design context agrees with
        the independently resolved target and chemical identity.
        """
        if not self.cfg.chemo_native.enabled:
            raise ValueError("Molecular mapping requires the native chemotherapy workflow")
        if allow_public_lookup is not True:
            raise ValueError("Explicit authorization for public molecular lookups is required")
        import sys

        frontend = Path(__file__).resolve().parents[3] / 'frontend'
        if str(frontend) not in sys.path:
            sys.path.insert(0, str(frontend))
        from molecular_runtime import runtime_context
        from onkorag.integrations.verify_complex import verify_runtime_context
        from onkorag.integrations.drug_models import molecule_features

        context = runtime_context(bundle, careplan)
        verification = verify_runtime_context(context)
        if verification.get('status') != 'matched':
            return {
                'status': 'blocked_molecular_mapping',
                'reason': verification.get('reason'),
                'clinical_release': False,
            }
        candidate = verification['candidate']
        adapted = deepcopy(row)
        design = adapted['design_context']
        if design['target_id'] not in candidate['uniprot']:
            return {'status': 'blocked_target_mismatch', 'clinical_release': False}
        if molecule_features(design['seed_smiles'])[0] != molecule_features(candidate['smiles'])[0]:
            return {'status': 'blocked_ligand_mismatch', 'clinical_release': False}
        design['protein_sequence'] = candidate['protein_sequence']
        result = self.run(adapted)
        result['molecular_mapping'] = {
            k: v for k, v in candidate.items() if k not in ('protein_sequence', 'smiles')
        }
        result['molecular_mapping']['status'] = 'single_snv_reference_target_match'
        return result

    def run(self, row):
        if self.cfg.chemo_native.enabled:
            from onkorag.integrations.drug_models import run_native

            return run_native(self.cfg, row, self.cache)
        fields(row, {"donor_id", "disease_id", "omics", "assay_protocol_id"})
        donor, disease, protocol = (text(row[k]) for k in ("donor_id", "disease_id", "assay_protocol_id"))
        omics = validate_omics(row["omics"])
        egress = EgressPolicy(self.cfg.privacy.egress_allowlist)
        for stage in ("design", "response"):
            service = self.cfg.chemotherapy[stage]
            if not service.enabled:
                raise ValueError("Deploy and enable both research services")
            for v in (service.endpoint, service.model, service.revision):
                text(v)
            number(service.timeout, True)
            egress.check(service.endpoint)
            url = urlparse(service.endpoint)
            if (
                url.username
                or url.password
                or url.query
                or url.fragment
                or url.scheme not in {"http", "https"}
                or (url.scheme != "https" and url.hostname not in {"localhost", "127.0.0.1"})
            ):
                raise ValueError("Use HTTPS without endpoint credentials")
        pipeline_id = chemo_pipeline_id(self.cfg, protocol)
        calibration = self.cfg.chemo_care.calibration_file
        cp = (
            ResponseConformal(
                calibration,
                pipeline_id,
                self.cfg.chemo_care.alpha_response,
                self.cfg.chemo_care.max_candidates,
            )
            if calibration
            else None
        )
        if cp:
            cp.check_donor(donor)  # reject leakage before paid calls
        key = digest(
            {
                "row": row,
                "pipeline_id": pipeline_id,
                "alpha": self.cfg.chemo_care.alpha_response,
                "calibration": Path(calibration).read_text(encoding="utf-8") if calibration else None,
            }
        )
        if key in self.cache:
            return deepcopy(self.cache[key])

        def call(stage, inputs):
            cfg = self.cfg.chemotherapy[stage]
            request = {
                "schema_version": "onkorag.chemo/v1",
                "stage": stage,
                "research_only": True,
                "model": cfg.model,
                "revision": cfg.revision,
                "inputs": inputs,
            }
            request["input_hash"] = digest(request)
            data = post_json(cfg.endpoint, request, cfg.token(), cfg.timeout, egress)
            trace = {k: request[k] for k in ("schema_version", "stage", "model", "revision", "input_hash")}
            if (
                not isinstance(data, dict)
                or any(data.get(k) != v for k, v in trace.items())
                or data.get("status") != "ok"
                or not isinstance(data.get("result"), dict)
            ):
                raise ProviderError("Invalid chemotherapy response binding")
            return data["result"], trace

        inputs = {"omics": omics, "disease_id": disease, "assay_protocol_id": protocol}
        design, design_trace = call(
            "design", {**inputs, "max_candidates": self.cfg.chemo_care.max_candidates}
        )
        fields(design, {"candidates"})
        candidates = design["candidates"]
        if not isinstance(candidates, list) or not 1 <= len(candidates) <= self.cfg.chemo_care.max_candidates:
            raise ValueError("Invalid candidate count")
        ids = []
        for c in candidates:
            fields(c, {"id", "structure", "target_ids", "rationale", "references"})
            ids.append(text(c["id"]))
            asset(c["structure"])
            text(c["rationale"])
            for name in ("target_ids", "references"):
                if not isinstance(c[name], list) or not c[name]:
                    raise ValueError("Candidate requires targets and reference identifiers")
                for item in c[name]:
                    text(item)
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate candidate IDs")
        # Unverified model prose is not sent as evidence to the response model.
        response, response_trace = call(
            "response",
            {
                **inputs,
                "candidates": [{k: c[k] for k in ("id", "structure", "target_ids")} for c in candidates],
            },
        )
        fields(response, {"assay_protocol_id", "units", "predictions"})
        predictions = response["predictions"]
        if (
            response["assay_protocol_id"] != protocol
            or response["units"] != "viability_fraction"
            or not isinstance(predictions, dict)
            or set(predictions) != set(ids)
        ):
            raise ValueError("Response assay or candidate identity mismatch")
        for v in predictions.values():
            fraction(v)
        uncertainty = (
            cp.intervals(predictions, donor)
            if cp
            else {
                "status": "uncalibrated",
                "intervals": None,
                "clinical_efficacy_established": False,
                "hallucination_free": False,
            }
        )
        result = {
            "status": "research_candidates_pending_validation",
            "clinical_release": False,
            "physically_synthesized": False,
            "pipeline_id": pipeline_id,
            "candidates": candidates,
            "evidence_status": "model_proposed_references_unverified",
            "response": response,
            "uncertainty": uncertainty,
            "provenance": {"design": design_trace, "response": response_trace},
        }
        self.cache[key] = deepcopy(result)
        return result
