def select_synthetic_regimen(gene, careplan_index):
    if not isinstance(gene, str) or gene == "":
        raise ValueError("gene must be a nonempty string")
    if gene.upper() != gene:
        raise ValueError("gene must be uppercase")
    if careplan_index != 3 and careplan_index != 7:
        raise ValueError("careplan_index must be 3 or 7")
    if gene == "PIK3CA" or gene == "AKT1" or gene == "PTEN":
        return {
            "gene": gene,
            "careplan_index": careplan_index,
            "drug": "capivasertib",
            "dose": {"value": 400, "unit": "mg"},
            "route": "oral",
            "schedule": "twice daily, 4 days on and 3 days off",
            "source": "https://www.accessdata.fda.gov/drugsatfda_docs/label/2026/218197s006lbl.pdf",
            "evidence_kind": "public_label_dose_synthetic_assignment",
            "assignment_basis": "alteration_group_label_context",
            "clinical_recommendation": False,
        }
    if gene == "ESR1":
        return {
            "gene": gene,
            "careplan_index": careplan_index,
            "drug": "elacestrant",
            "dose": {"value": 345, "unit": "mg"},
            "route": "oral",
            "schedule": "once daily with food",
            "source": "https://www.accessdata.fda.gov/drugsatfda_docs/label/2026/217639s007lbl.pdf",
            "evidence_kind": "public_label_dose_synthetic_assignment",
            "assignment_basis": "esr1_label_context",
            "clinical_recommendation": False,
        }
    return {
        "gene": gene,
        "careplan_index": careplan_index,
        "drug": "capecitabine",
        "dose": {"value": 1250, "unit": "mg/m2"},
        "route": "oral",
        "schedule": "twice daily days 1-14 of a 21-day toy cycle",
        "source": "https://www.accessdata.fda.gov/drugsatfda_docs/label/2022/020896s044lbl.pdf",
        "evidence_kind": "public_label_dose_synthetic_assignment",
        "assignment_basis": "toy_fallback_not_biomarker_indicated",
        "clinical_recommendation": False,
    }
