"""Plan canonical reference structure requests for protein accessions."""
def _is_nonempty_str(value):
    return isinstance(value, str) and value != ""


def _is_valid_accession(value):
    if not isinstance(value, str):
        return False
    if len(value) < 6 or len(value) > 10:
        return False
    for ch in value:
        if not (("A" <= ch <= "Z") or ("0" <= ch <= "9")):
            return False
    return True


def _is_standard_amino_acid(ch):
    return isinstance(ch, str) and len(ch) == 1 and ch in "ACDEFGHIKLMNPQRSTVWY"


def _is_standard_protein(value):
    if not isinstance(value, str) or value == "":
        return False
    for ch in value:
        if not _is_standard_amino_acid(ch):
            return False
    return True


def _is_positive_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _lexical_less(a, b):
    return a < b


def _insert_lexical(items, value):
    result = []
    placed = False
    for existing in items:
        if not placed and _lexical_less(value, existing):
            result.append(value)
            placed = True
        result.append(existing)
    if not placed:
        result.append(value)
    return result


def _dedupe_lexical(values):
    ordered = []
    for value in values:
        if value not in ordered:
            ordered = _insert_lexical(ordered, value)
    return ordered


def _collect_accessions(accessions):
    valid = []
    if isinstance(accessions, list):
        for value in accessions:
            if _is_valid_accession(value) and value not in valid:
                valid.append(value)
    return _dedupe_lexical(valid)


def _collect_target_pairs(matches):
    pairs = []
    for match in matches:
        if not isinstance(match, dict):
            continue
        drug = match.get("drug")
        gene = match.get("gene")
        if not _is_nonempty_str(drug) or not _is_nonempty_str(gene):
            continue
        pair = (drug, gene)
        if pair not in pairs:
            pairs.append(pair)
    ordered = []
    for pair in pairs:
        placed = False
        rebuilt = []
        for existing in ordered:
            if not placed and _lexical_less(pair, existing):
                rebuilt.append(pair)
                placed = True
            rebuilt.append(existing)
        if not placed:
            rebuilt.append(pair)
        ordered = rebuilt
    return ordered


def _merge_accessions_for_pair(matches, drug, gene):
    merged = []
    for match in matches:
        if not isinstance(match, dict):
            continue
        if match.get("drug") != drug or match.get("gene") != gene:
            continue
        for value in _collect_accessions(match.get("accessions")):
            if value not in merged:
                merged.append(value)
    return _dedupe_lexical(merged)


def _find_reference_transcript(transcripts, gene):
    found = []
    if isinstance(transcripts, list):
        for item in transcripts:
            if not isinstance(item, dict):
                continue
            if item.get("gene") == gene and item.get("status") == "reference_only":
                found.append(item)
    return found


def _parse_amino_acids(value):
    if not isinstance(value, str):
        return None
    if len(value) != 3 or value[1] != "/":
        return None
    ref = value[0]
    alt = value[2]
    if not _is_standard_amino_acid(ref) or not _is_standard_amino_acid(alt):
        return None
    if ref == alt:
        return None
    return (ref, alt)


def _unresolved_row(drug, gene, reason):
    return {"drug": drug, "gene": gene, "reason": reason}


def _context_unresolved():
    return {
        "status": "unresolved",
        "requests": [],
        "unresolved": [{"reason": "drug_target_context_not_eligible"}],
        "interpretation": "Canonical reference verification only; not a patient-specific or mutant fold; no binding or efficacy inference.",
    }


def _prepare_request(drug, gene, transcript_item, accessions):
    transcript = transcript_item.get("transcript")
    translation_id = transcript_item.get("translation_id")
    reference_protein = transcript_item.get("reference_protein")
    if not _is_nonempty_str(transcript):
        return (None, "reference_sequence_not_verified")
    if not _is_nonempty_str(translation_id):
        return (None, "reference_sequence_not_verified")
    if not _is_standard_protein(reference_protein):
        return (None, "reference_sequence_not_verified")
    mapping = transcript_item.get("variant_mapping")
    if not isinstance(mapping, dict) or mapping.get("status") != "single_snv_applied":
        return (None, "single_coding_snv_not_resolved")
    position = mapping.get("protein_position")
    amino_acids = mapping.get("amino_acids")
    parsed = _parse_amino_acids(amino_acids)
    if not _is_positive_int(position) or parsed is None:
        return (None, "mutation_annotation_invalid")
    if position > len(reference_protein):
        return (None, "mutation_annotation_invalid")
    ref_aa = parsed[0]
    alt_aa = parsed[1]
    if reference_protein[position - 1] != ref_aa:
        return (None, "mutation_reference_residue_mismatch")
    if len(accessions) == 0:
        return (None, "valid_target_accession_missing")
    request = {
        "drug": drug,
        "gene": gene,
        "transcript": transcript,
        "translation_id": translation_id,
        "reference_protein": reference_protein,
        "candidate_accessions": accessions,
        "mutation": {
            "residue": position,
            "reference_amino_acid": ref_aa,
            "alternate_amino_acid": alt_aa,
            "label": ref_aa + str(position) + alt_aa,
        },
        "egress": "accession_only",
        "patient_specific": False,
    }
    return (request, None)


def plan_reference_fold_requests(context):
    if not isinstance(context, dict):
        return _context_unresolved()
    drug_first = context.get("drug_first")
    if not isinstance(drug_first, dict):
        return _context_unresolved()
    if drug_first.get("status") != "eligible":
        return _context_unresolved()
    matches = drug_first.get("matches")
    if not isinstance(matches, list):
        return _context_unresolved()
    transcripts = context.get("reference_transcripts")
    pairs = _collect_target_pairs(matches)
    requests = []
    unresolved = []
    for pair in pairs:
        drug = pair[0]
        gene = pair[1]
        accessions = _merge_accessions_for_pair(matches, drug, gene)
        found = _find_reference_transcript(transcripts, gene)
        if len(found) != 1:
            unresolved.append(_unresolved_row(drug, gene, "reference_transcript_not_unique"))
            continue
        request, reason = _prepare_request(drug, gene, found[0], accessions)
        if request is None:
            unresolved.append(_unresolved_row(drug, gene, reason))
        else:
            requests.append(request)
    if len(requests) > 0:
        status = "requests_prepared"
    else:
        status = "unresolved"
    interpretation = (
        "Canonical reference verification only; not a patient-specific or mutant fold; "
        "no binding or efficacy inference."
    )
    return {
        "status": status,
        "requests": requests,
        "unresolved": unresolved,
        "interpretation": interpretation,
    }
