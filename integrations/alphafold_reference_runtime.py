"""Resolve planned reference folds and report their retrieval status."""
import hashlib
from onkorag.integrations.reference_fold_artifact import build_reference_fold


def _is_int_excluding_bool(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _is_uppercase_alnum_6_10(value):
    if not isinstance(value, str):
        return False
    if len(value) < 6 or len(value) > 10:
        return False
    for ch in value:
        if not (("A" <= ch <= "Z") or ("0" <= ch <= "9")):
            return False
    return True


def _is_https_url(value):
    return isinstance(value, str) and value.startswith("https://")


def _unresolved_entry(reason, request=None):
    entry = {"reason": reason}
    if isinstance(request, dict):
        drug = request.get("drug")
        gene = request.get("gene")
        if isinstance(drug, str) and drug:
            entry["drug"] = drug
        if isinstance(gene, str) and gene:
            entry["gene"] = gene
    return entry


def _validate_request(request):
    if not isinstance(request, dict):
        return False
    for key in ("drug", "gene", "transcript", "translation_id", "reference_protein"):
        value = request.get(key)
        if not isinstance(value, str) or not value:
            return False
    accessions = request.get("candidate_accessions")
    if not isinstance(accessions, list) or not accessions:
        return False
    for accession in accessions:
        if not _is_uppercase_alnum_6_10(accession):
            return False
    if request.get("egress") != "accession_only":
        return False
    if request.get("patient_specific") is not False:
        return False
    if not isinstance(request.get("mutation"), dict):
        return False
    return True


def _uniprot_url(accession):
    return "https://rest.uniprot.org/uniprotkb/" + accession + ".json"


def _alphafold_url(accession):
    return "https://alphafold.ebi.ac.uk/api/prediction/" + accession


def _model_matches(model, accession, reference_protein):
    if not isinstance(model, dict):
        return False
    if model.get("uniprotAccession") != accession:
        return False
    if model.get("uniprotSequence") != reference_protein:
        return False
    start = model.get("uniprotStart")
    if not _is_int_excluding_bool(start) or start != 1:
        return False
    end = model.get("uniprotEnd")
    if not _is_int_excluding_bool(end) or end != len(reference_protein):
        return False
    entry_id = model.get("entryId")
    if not isinstance(entry_id, str) or not entry_id:
        return False
    created = model.get("modelCreatedDate")
    if not isinstance(created, str) or not created:
        return False
    version = model.get("latestVersion")
    if not _is_int_excluding_bool(version) or version <= 0:
        return False
    if not _is_https_url(model.get("pdbUrl")):
        return False
    if not _is_https_url(model.get("paeDocUrl")):
        return False
    return True


def _process_request(request, adapter):
    drug = request.get("drug")
    gene = request.get("gene")
    transcript = request.get("transcript")
    translation_id = request.get("translation_id")
    reference_protein = request.get("reference_protein")
    accessions = request.get("candidate_accessions")
    mutation = request.get("mutation")

    exact_pairs = []
    for accession in accessions:
        uniprot_url = _uniprot_url(accession)
        uniprot_doc = adapter.get(uniprot_url)
        if not isinstance(uniprot_doc, dict):
            continue
        if uniprot_doc.get("primaryAccession") != accession:
            continue
        sequence = uniprot_doc.get("sequence")
        if not isinstance(sequence, dict):
            continue
        if sequence.get("value") != reference_protein:
            continue
        alphafold_url = _alphafold_url(accession)
        prediction = adapter.get(alphafold_url)
        if not isinstance(prediction, list):
            continue
        for model in prediction:
            if _model_matches(model, accession, reference_protein):
                exact_pairs.append({
                    "accession": accession,
                    "model": model,
                    "uniprot_url": uniprot_url,
                    "alphafold_url": alphafold_url,
                })

    if len(exact_pairs) != 1:
        return None, "exact_accession_model_not_unique"

    pair = exact_pairs[0]
    model = pair["model"]
    pdb_url = model.get("pdbUrl")
    pae_url = model.get("paeDocUrl")

    pdb_document = adapter.get(pdb_url, text=True)
    if not isinstance(pdb_document, str):
        return None, "reference_fold_retrieval_or_validation_failed"
    pae_document = adapter.get(pae_url)
    if not isinstance(pae_document, list):
        return None, "reference_fold_retrieval_or_validation_failed"

    structure_sha256 = hashlib.sha256(pdb_document.encode("utf-8")).hexdigest()
    pae_sha256 = hashlib.sha256(repr(pae_document).encode("utf-8")).hexdigest()

    model_input = {
        "entry_id": model.get("entryId"),
        "accession": pair["accession"],
        "model_version": model.get("latestVersion"),
        "model_created_date": model.get("modelCreatedDate"),
        "structure_source": pdb_url,
        "pae_source": pae_url,
        "structure_sha256": structure_sha256,
        "pae_sha256": pae_sha256,
    }

    fold = build_reference_fold(pdb_document, pae_document, model_input, mutation)
    if not isinstance(fold, dict):
        return None, "reference_fold_retrieval_or_validation_failed"

    fold["drug"] = drug
    fold["gene"] = gene
    fold["transcript"] = transcript
    fold["translation_id"] = translation_id
    fold["uniprot"] = pair["accession"]
    fold["sources"] = [
        pair["uniprot_url"],
        pair["alphafold_url"],
        pdb_url,
        pae_url,
    ]
    return fold, None


def resolve_reference_folds(plan, adapter):
    interpretation = (
        "Canonical reference predictions only; pLDDT and PAE are uncalibrated "
        "model metrics; no mutant, patient-specific, binding or efficacy inference."
    )

    if not isinstance(plan, dict):
        return {
            "status": "unresolved",
            "folds": [],
            "unresolved": [{"reason": "reference_fold_requests_not_prepared"}],
            "patient_specific": False,
            "egress": "accession_only",
            "interpretation": interpretation,
        }

    if plan.get("status") != "requests_prepared":
        return {
            "status": "unresolved",
            "folds": [],
            "unresolved": [{"reason": "reference_fold_requests_not_prepared"}],
            "patient_specific": False,
            "egress": "accession_only",
            "interpretation": interpretation,
        }

    requests = plan.get("requests")
    if not isinstance(requests, list):
        return {
            "status": "unresolved",
            "folds": [],
            "unresolved": [{"reason": "reference_fold_requests_not_prepared"}],
            "patient_specific": False,
            "egress": "accession_only",
            "interpretation": interpretation,
        }

    folds = []
    unresolved = []

    for request in requests:
        if not _validate_request(request):
            unresolved.append(_unresolved_entry("invalid_reference_fold_request", request))
            continue
        try:
            fold, reason = _process_request(request, adapter)
        except Exception:
            fold = None
            reason = "reference_fold_retrieval_or_validation_failed"
        if fold is None:
            unresolved.append(_unresolved_entry(reason, request))
        else:
            folds.append(fold)

    if folds and not unresolved:
        status = "reference_folds_established"
    elif folds and unresolved:
        status = "partial"
    else:
        status = "unresolved"

    return {
        "status": status,
        "folds": folds,
        "unresolved": unresolved,
        "patient_specific": False,
        "egress": "accession_only",
        "interpretation": interpretation,
    }
