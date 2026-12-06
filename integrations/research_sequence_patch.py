def build_sequence_field_patch(request_payload):
    if not isinstance(request_payload, dict):
        raise ValueError("request_payload must be a dict")
    if request_payload.get("population") != "breast":
        raise ValueError("population must be breast")
    case_id = request_payload.get("case_id")
    if not isinstance(case_id, str) or case_id.strip() == "":
        raise ValueError("case_id must be a nonempty string")
    requirements = request_payload.get("scientific_requirements")
    if not isinstance(requirements, list):
        raise ValueError("scientific_requirements must be a list")
    recognized = [
        "reference_protein_match",
        "patient_isoform_evidence",
        "complete_variant_set",
        "haplotype_phase",
    ]
    seen = []
    rows = {}
    for row in requirements:
        if not isinstance(row, dict):
            raise ValueError("each scientific requirement must be a dict")
        field = row.get("field")
        if field not in recognized:
            raise ValueError("unknown scientific requirement field")
        if field in seen:
            raise ValueError("duplicate scientific requirement field")
        seen.append(field)
        if row.get("recipient") != "research":
            raise ValueError("recipient must be research")
        if row.get("patient_fact") is not False:
            raise ValueError("patient_fact must be False")
        rows[field] = row
    blocked_fields = []
    if "reference_protein_match" in seen:
        ref_row = rows["reference_protein_match"]
        if ref_row.get("allow_simulation_assumption") is not False:
            raise ValueError("reference_protein_match must not allow simulation assumption")
        blocked_fields.append("reference_protein_match")
    simulatable = [
        "patient_isoform_evidence",
        "complete_variant_set",
        "haplotype_phase",
    ]
    produced = []
    for field in simulatable:
        if field not in seen:
            continue
        row = rows[field]
        if row.get("allow_simulation_assumption") is not True:
            raise ValueError("simulatable field must allow simulation assumption")
        if row.get("provenance_required") != "simulation_assumption":
            raise ValueError("simulatable field must require simulation_assumption provenance")
        if field == "patient_isoform_evidence":
            value = {
                "status": "simulated_reference_isoform",
                "patient_assay": False,
            }
        elif field == "complete_variant_set":
            value = {
                "status": "simulated_target_gene_scope",
                "complete_genome": False,
            }
        else:
            value = {
                "status": "simulation_ensemble",
                "scenarios": ["in_cis", "in_trans"],
                "selected": None,
            }
        produced.append({
            "field": field,
            "value": value,
            "source_kind": "simulation_assumption",
            "provenance": "simulation_assumption",
            "patient_fact": False,
        })
    if len(produced) == 0:
        raise ValueError("no simulatable field present")
    has_gene = "gene" in request_payload
    has_transcript = "transcript_id" in request_payload
    target = None
    if has_gene or has_transcript:
        if not has_gene or not has_transcript:
            raise ValueError("target context requires both gene and transcript_id")
        gene = request_payload.get("gene")
        transcript_id = request_payload.get("transcript_id")
        if not isinstance(gene, str) or gene.strip() == "":
            raise ValueError("gene must be a nonempty string")
        if not isinstance(transcript_id, str) or transcript_id.strip() == "":
            raise ValueError("transcript_id must be a nonempty string")
        if gene != gene.strip():
            raise ValueError("gene must not have surrounding whitespace")
        if transcript_id != transcript_id.strip():
            raise ValueError("transcript_id must not have surrounding whitespace")
        target = {
            "gene": gene,
            "transcript_id": transcript_id,
        }
    result = {
        "population": "breast",
        "provenance": "research_agent_reviewed_patch",
        "case_id": case_id,
        "overwrite_existing": False,
        "uncertainty": {
            "status": "uncalibrated",
            "reason": "toy_sequence_simulation_assumptions",
        },
        "fields": produced,
        "blocked_fields": blocked_fields,
    }
    if target is not None:
        result["target"] = target
    return result
