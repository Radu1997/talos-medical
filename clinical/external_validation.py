def prepare_external_validation(records, development_site):
    unresolved = []
    if not isinstance(development_site, str) or development_site.strip() == "":
        unresolved.append({"reason": "deidentified_external_records_required"})
    if not isinstance(records, list) or len(records) == 0:
        if len(unresolved) == 0:
            unresolved.append({"reason": "deidentified_external_records_required"})
        return {
            "status": "unresolved",
            "record_count": 0,
            "observed_outcome_count": 0,
            "external_sites": [],
            "unresolved": unresolved,
            "validation_performed": False,
            "performance_metrics": {},
        }
    seen_ids = {}
    sites = {}
    observed = 0
    valid = True
    for record in records:
        if not isinstance(record, dict):
            valid = False
            break
        patient_id = record.get("patient_id")
        if not isinstance(patient_id, str) or patient_id.strip() == "":
            valid = False
            break
        if patient_id in seen_ids:
            valid = False
            break
        seen_ids[patient_id] = True
        if record.get("deidentified") is not True:
            valid = False
            break
        site = record.get("site")
        if not isinstance(site, str) or site.strip() == "":
            valid = False
            break
        if site == development_site:
            valid = False
            break
        outcome = record.get("outcome_observed")
        if not isinstance(outcome, bool):
            valid = False
            break
        if outcome is True:
            observed = observed + 1
        sites[site] = True
    if not valid:
        return {
            "status": "unresolved",
            "record_count": 0,
            "observed_outcome_count": 0,
            "external_sites": [],
            "unresolved": [{"reason": "deidentified_external_records_required"}],
            "validation_performed": False,
            "performance_metrics": {},
        }
    site_list = []
    for site in sites.keys():
        site_list.append(site)
    ordered = []
    remaining = []
    for site in site_list:
        remaining.append(site)
    while len(remaining) > 0:
        smallest = remaining[0]
        for site in remaining:
            if site < smallest:
                smallest = site
        ordered.append(smallest)
        next_remaining = []
        removed = False
        for site in remaining:
            if site == smallest and not removed:
                removed = True
            else:
                next_remaining.append(site)
        remaining = next_remaining
    return {
        "status": "ready_for_external_validation",
        "record_count": len(records),
        "observed_outcome_count": observed,
        "external_sites": ordered,
        "unresolved": [],
        "validation_performed": False,
        "performance_metrics": {},
        "patient_level_split_required": True,
    }
