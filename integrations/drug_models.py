"""Native molecular NIM clients and local omics/assay workflow orchestration."""

from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
from urllib.parse import urlparse

from onkorag.privacy.egress import EgressPolicy
from onkorag.integrations.http import ProviderError, post_json
from onkorag.integrations.contracts import digest, fields, text, number
from onkorag.integrations.omics import embed_omics, retrosynthesis
from onkorag.model.viability import ViabilityModel, vector


def settings_for(cfg):
    return json.loads(Path(cfg.chemo_native.settings_file).read_text(encoding="utf-8"))


def native_pipeline_id(cfg, protocol):
    source = Path(__file__).parents[1]
    return digest(
        {
            "protocol": protocol,
            "settings": settings_for(cfg),
            "design_model": cfg.chemo_native.design_model,
            "max_candidates": cfg.chemo_care.max_candidates,
            "services": {
                s: {k: getattr(cfg.chemotherapy[s], k) for k in ("endpoint", "model", "revision")}
                for s in (cfg.chemo_native.design_model, "boltz2")
            },
            "viability_model": Path(cfg.chemo_native.viability_model_file).read_text(encoding="utf-8")
            if cfg.chemo_native.viability_model_file
            else None,
            "code": {
                p: digest((source / p).read_text(encoding="utf-8"))
                for p in (
                    "integrations/drug_models.py",
                    "integrations/omics.py",
                    "integrations/contracts.py",
                    "model/viability.py",
                    "workflows/chemotherapy.py",
                    "encoders/patient.py",
                )
            },
        }
    )


class NativeClient:
    def __init__(self, cfg, egress):
        if not cfg.enabled:
            raise ValueError("Enable the selected native model service")
        for v in (cfg.model, cfg.revision, cfg.endpoint):
            text(v)
        number(cfg.timeout, True)
        egress.check(cfg.endpoint)
        parsed = urlparse(cfg.endpoint)
        if (
            parsed.scheme not in {"https", "http"}
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or (parsed.scheme != "https" and parsed.hostname not in {"localhost", "127.0.0.1"})
        ):
            raise ValueError("Native remote endpoints require HTTPS without URL credentials")
        self.cfg, self.egress = cfg, egress

    def call(self, payload):
        data = post_json(self.cfg.endpoint, payload, self.cfg.token(), self.cfg.timeout, self.egress)
        if not isinstance(data, dict):
            raise ProviderError("Native inference requires a completed JSON object")
        try:
            response_hash = digest(data)
        except (ValueError, TypeError):
            raise ProviderError("Native inference returned nonfinite or invalid JSON values") from None
        trace = {
            "model": self.cfg.model,
            "configured_revision": self.cfg.revision,
            "request_hash": digest(payload),
            "response_hash": response_hash,
            "revision_attested_by_provider": False,
        }
        return data, trace


class GenMol(NativeClient):
    def generate(self, seed, count):
        data, trace = self.call({"smiles": seed, "num_molecules": count, "unique": True, "scoring": "QED"})
        molecules = data.get("molecules")
        if not isinstance(molecules, list):
            raise ProviderError("Invalid GenMol response")
        return [m["smiles"] for m in molecules], trace


class MolMIM(NativeClient):
    def generate(self, seed, count):
        data, trace = self.call(
            {
                "smi": seed,
                "num_molecules": count,
                "algorithm": "CMA-ES",
                "property_name": "QED",
                "iterations": 10,
                "particles": 20,
            }
        )
        generated = data.get("generated")
        if generated is None and "molecules" in data:
            molecules = data["molecules"]
            if isinstance(molecules, str):
                molecules = json.loads(molecules)
            if not isinstance(molecules, list):
                raise ProviderError("Invalid hosted MolMIM molecules")
            generated = [m["sample"] for m in molecules]
        if not isinstance(generated, list) or any(not isinstance(s, str) for s in generated):
            raise ProviderError("Invalid MolMIM generate response; expected a SMILES list")
        return generated, trace


class Boltz2(NativeClient):
    def bind(self, protein, smiles):
        if (
            not isinstance(protein, str)
            or not 1 <= len(protein) <= 4096
            or not set(protein) <= set("ACDEFGHIKLMNPQRSTVWYX")
        ):
            raise ValueError("Invalid target protein sequence")
        data, trace = self.call(
            {
                "polymers": [{"id": "A", "molecule_type": "protein", "sequence": protein}],
                "ligands": [{"id": "L1", "smiles": smiles, "predict_affinity": True}],
                "diffusion_samples": 1,
            }
        )
        affinity = data.get("affinities", {}).get("L1", {})
        values = {}
        for k in ("affinity_pred_value", "affinity_probability_binary"):
            v = affinity.get(k)
            if (
                not isinstance(v, list)
                or len(v) != 1
                or type(v[0]) not in (int, float)
                or not math.isfinite(v[0])
            ):
                raise ProviderError("Missing or invalid Boltz-2 affinity result")
            values[k] = float(v[0])
        if not 0 <= values["affinity_probability_binary"] <= 1:
            raise ProviderError("Invalid Boltz binder probability")
        return {
            **values,
            "affinity_units": "log10_IC50_micromolar",
            "endpoint": "binding_not_cell_viability",
        }, trace


def molecule_features(smiles):
    from rdkit import Chem
    from rdkit.Chem import Descriptors, Lipinski, Crippen, rdMolDescriptors

    if not isinstance(smiles, str) or len(smiles) > 4096:
        raise ValueError("Invalid molecular representation")
    mol = Chem.MolFromSmiles(smiles)
    if mol is None or mol.GetNumAtoms() == 0 or any(a.GetAtomicNum() == 0 for a in mol.GetAtoms()):
        raise ValueError("Invalid or incomplete generated molecule")
    canonical = Chem.MolToSmiles(mol, isomericSmiles=True)
    return canonical, [
        Descriptors.MolWt(mol),
        Crippen.MolLogP(mol),
        rdMolDescriptors.CalcTPSA(mol),
        Lipinski.NumHDonors(mol),
        Lipinski.NumHAcceptors(mol),
        Lipinski.NumRotatableBonds(mol),
    ]


def feature_spec(cfg, settings, context, protocol):
    return {
        "version": "omics-descriptors-boltz-exposure/v1",
        "omics_model": settings["omics_model"],
        "omics_revision": settings["omics_revision"],
        "embedding_dimensions": settings["embedding_dimensions"],
        "boltz_revision": cfg.chemotherapy["boltz2"].revision,
        "target_sequence_sha256": hashlib.sha256(context["protein_sequence"].encode()).hexdigest(),
        "assay_protocol_id": protocol,
        "preprocessing_id": digest(settings),
    }


def response_features(embedding, descriptors, binding, concentration, hours):
    number(concentration, True)
    number(hours, True)
    return vector(
        [
            *embedding,
            *descriptors,
            binding["affinity_pred_value"],
            binding["affinity_probability_binary"],
            math.log10(concentration),
            math.log10(hours),
        ]
    ).tolist()


def run_native(cfg, row, cache):
    from onkorag.workflows.chemotherapy import validate_omics, ResponseConformal

    fields(row, {"donor_id", "disease_id", "omics", "assay_protocol_id", "design_context"})
    for k in ("donor_id", "disease_id", "assay_protocol_id"):
        text(row[k])
    omics = validate_omics(row["omics"])
    context = row["design_context"]
    fields(
        context,
        {
            "target_id",
            "protein_sequence",
            "seed_smiles",
            "review_id",
            "references",
            "concentration_um",
            "exposure_hours",
        },
    )
    for k in ("target_id", "protein_sequence", "seed_smiles", "review_id"):
        text(context[k])
    if not isinstance(context["references"], list) or not context["references"]:
        raise ValueError("Supply reviewed target-selection references")
    for r in context["references"]:
        text(r)
    for k in ("concentration_um", "exposure_hours"):
        number(context[k], True)
    if len(context["protein_sequence"]) > 4096 or not set(context["protein_sequence"]) <= set(
        "ACDEFGHIKLMNPQRSTVWYX"
    ):
        raise ValueError("Invalid target protein")
    # Real chemistry dependency and complete seed validation before paid requests.
    molecule_features(context["seed_smiles"])
    settings = settings_for(cfg)
    egress = EgressPolicy(cfg.privacy.egress_allowlist)
    generator = (GenMol if cfg.chemo_native.design_model == "genmol" else MolMIM)(
        cfg.chemotherapy[cfg.chemo_native.design_model], egress
    )
    boltz = Boltz2(cfg.chemotherapy["boltz2"], egress)
    spec = feature_spec(cfg, settings, context, row["assay_protocol_id"])
    model = (
        ViabilityModel(cfg.chemo_native.viability_model_file, spec)
        if cfg.chemo_native.viability_model_file
        else None
    )
    if model and row["donor_id"] in model.donors:
        raise ValueError("Inference donor overlaps viability development")
    pipeline_id = native_pipeline_id(cfg, row["assay_protocol_id"])
    calibration = cfg.chemo_care.calibration_file
    cp = (
        ResponseConformal(
            calibration, pipeline_id, cfg.chemo_care.alpha_response, cfg.chemo_care.max_candidates
        )
        if calibration
        else None
    )
    if cp:
        cp.check_donor(row["donor_id"])
        if model and cp.donors & model.donors:
            raise ValueError("Conformal calibration overlaps actual viability development donors")
    key = digest(
        {
            "row": row,
            "pipeline": pipeline_id,
            "alpha": cfg.chemo_care.alpha_response,
            "calibration": Path(calibration).read_text(encoding="utf-8") if calibration else None,
        }
    )
    if key in cache:
        return deepcopy(cache[key])
    embedding = (
        embed_omics(omics, settings)
        if model or settings.get("compute_features_without_model", False)
        else None
    )
    smiles_list, generation_trace = generator.generate(context["seed_smiles"], cfg.chemo_care.max_candidates)
    if not 1 <= len(smiles_list) <= cfg.chemo_care.max_candidates:
        raise ProviderError("Native generator returned invalid candidate count")
    molecules, seen = [], set()
    for smiles in smiles_list:
        canonical, descriptors = molecule_features(smiles)
        if canonical not in seen:
            molecules.append((canonical, descriptors))
            seen.add(canonical)
    candidates, bindings, traces, predictions, features, routes = [], {}, {}, {}, {}, {}
    for canonical, descriptors in molecules:
        cid = "molecule-" + hashlib.sha256(canonical.encode()).hexdigest()
        structure = {"id": cid, "sha256": hashlib.sha256(canonical.encode()).hexdigest()}
        candidates.append(
            {
                "id": cid,
                "structure": structure,
                "smiles": canonical,
                "target_ids": [context["target_id"]],
                "references": context["references"],
                "rationale": "Generated around a reviewed seed; target relevance supplied by the input review.",
            }
        )
        binding, trace = boltz.bind(context["protein_sequence"], canonical)
        bindings[cid], traces[cid] = binding, trace
        if embedding is not None:
            features[cid] = response_features(
                embedding, descriptors, binding, context["concentration_um"], context["exposure_hours"]
            )
            predictions[cid] = model.predict(features[cid], row["donor_id"]) if model else None
        else:
            predictions[cid] = None
        if settings.get("retrosynthesis"):
            try:
                routes[cid] = retrosynthesis(canonical, settings["retrosynthesis"])
            except (ImportError, OSError, ValueError, RuntimeError) as exc:
                routes[cid] = {
                    "status": "unavailable",
                    "reason": type(exc).__name__,
                    "experimentally_verified": False,
                }
    complete = all(v is not None for v in predictions.values())
    response_status = (
        "predicted" if complete else "out_of_training_support" if model else "missing_assay_trained_model"
    )
    uncertainty = (
        cp.intervals(predictions, row["donor_id"])
        if complete and cp
        else {
            "status": "uncalibrated" if complete else "viability_unavailable",
            "intervals": None,
            "clinical_efficacy_established": False,
            "hallucination_free": False,
        }
    )
    result = {
        "status": "research_candidates_pending_validation"
        if complete
        else "research_binding_only_viability_unavailable",
        "clinical_release": False,
        "physically_synthesized": False,
        "pipeline_id": pipeline_id,
        "candidates": candidates,
        "binding": bindings,
        "retrosynthesis": routes,
        "response": {
            "status": response_status,
            "assay_protocol_id": row["assay_protocol_id"],
            "units": "viability_fraction",
            "predictions": predictions,
            "concentration_um": context["concentration_um"],
            "exposure_hours": context["exposure_hours"],
        },
        "uncertainty": uncertainty,
        "feature_spec": spec,
        "response_features": features,
        "evidence_status": "target_selection_operator_reviewed_not_independently_verified",
        "provenance": {
            "generation": generation_trace,
            "binding": traces,
            "omics": {
                "used": embedding is not None,
                "model": settings["omics_model"],
                "revision": settings["omics_revision"],
            },
        },
    }
    from onkorag.conformal.adaptive_domains import structure_uncertainty, study_uncertainty

    result["uncertainty_domains"] = {
        "assay_response": uncertainty,
        "structure": structure_uncertainty(None),
        "study": study_uncertainty(None),
        "retrosynthesis": {
            "status": "uncalibrated",
            "reason": "Predicted routes require independent experimental verification; assay coverage does not apply.",
        },
    }
    cache[key] = deepcopy(result)
    return result
