def summarize_coverage(rows):
    states = [
        "no_protein_altering_variant",
        "partial_coverage",
        "completed",
        "folding",
        "failed",
        "mapping_ready",
        "evidence_unavailable",
    ]
    counts = {}
    for state in states:
        counts[state] = 0
    records = []
    seen = {}
    for row in rows:
        subject = row.get("subject")
        if not isinstance(subject, str) or subject.strip() == "":
            raise ValueError("invalid subject")
        if subject in seen:
            raise ValueError("duplicate subject")
        seen[subject] = True
        protein_altering = row.get("protein_altering")
        verified = row.get("verified")
        completed = row.get("completed")
        running = row.get("running")
        failed = row.get("failed")
        unresolved = row.get("unresolved")
        plddt_complete = row.get("plddt_complete")
        pae_complete = row.get("pae_complete")
        if protein_altering is not True and protein_altering is not False:
            raise ValueError("invalid protein_altering")
        if plddt_complete is not True and plddt_complete is not False:
            raise ValueError("invalid plddt_complete")
        if pae_complete is not True and pae_complete is not False:
            raise ValueError("invalid pae_complete")
        for value in (verified, completed, running, failed, unresolved):
            if value is not True and value is not False:
                if not isinstance(value, int):
                    raise ValueError("invalid count")
                if value < 0:
                    raise ValueError("invalid count")
            else:
                raise ValueError("invalid count")
        if completed + running + failed > verified:
            raise ValueError("inconsistent counts")
        if protein_altering is False:
            if completed != 0 or running != 0 or failed != 0 or unresolved != 0 or verified != 0:
                raise ValueError("inconsistent no protein altering")
            if plddt_complete is not False or pae_complete is not False:
                raise ValueError("inconsistent no protein altering")
            state = "no_protein_altering_variant"
        else:
            confidence_ok = plddt_complete is True and pae_complete is True
            if completed > 0 and unresolved > 0:
                state = "partial_coverage"
            elif completed == verified and completed > 0 and running == 0 and failed == 0 and unresolved == 0 and confidence_ok:
                state = "completed"
            elif running > 0:
                state = "folding"
            elif failed > 0 and running == 0:
                state = "failed"
            elif verified > completed + running + failed and unresolved == 0:
                state = "mapping_ready"
            else:
                state = "evidence_unavailable"
            if completed > 0 and not confidence_ok and state != "partial_coverage":
                state = "evidence_unavailable"
        partial = state == "partial_coverage"
        counts[state] = counts[state] + 1
        records.append({"subject": subject, "state": state, "partial": partial})
    total = len(records)
    return {
        "records": records,
        "total": total,
        "counts": counts,
        "folds_submitted": 0,
        "patient_facts_modified": False,
    }
