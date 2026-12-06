"""Evidence-bound pharmacology checks; absence of a rule is never proof of safety."""
from copy import deepcopy


def assess_pharmacology_safety(drug, medications, conditions, rules):
    if not isinstance(drug, str) or not drug:
        raise ValueError("drug required")
    if not isinstance(medications, list) or not isinstance(conditions, list) or not isinstance(rules, list):
        raise ValueError("medication, condition and rule lists required")
    if any(not isinstance(x, str) or not x for x in medications + conditions):
        raise ValueError("medications and conditions must be nonempty strings")
    if len(set(medications)) != len(medications) or len(set(conditions)) != len(conditions):
        raise ValueError("duplicate medication or condition")
    matches = [row for row in rules if isinstance(row, dict) and row.get("drug") == drug and row.get("reviewed") is True]
    if len(matches) != 1:
        return {"status": "unresolved", "drug": drug, "interactions": [], "contraindications": [],
                "unresolved": [{"reason": "reviewed_pharmacology_rule_missing"}], "safe": None,
                "clinical_recommendation": False}
    rule = matches[0]
    if not isinstance(rule.get("source"), str) or not rule["source"]:
        raise ValueError("pharmacology source required")
    interactions = rule.get("interactions")
    contraindications = rule.get("contraindications")
    if not isinstance(interactions, list) or not isinstance(contraindications, list):
        raise ValueError("interaction and contraindication lists required")
    for row in interactions:
        if not isinstance(row, dict) or any(not isinstance(row.get(key), str) or not row[key] for key in ("other", "severity", "mechanism", "evidence")):
            raise ValueError("complete interaction pharmacology required")
    for row in contraindications:
        if not isinstance(row, dict) or any(not isinstance(row.get(key), str) or not row[key] for key in ("condition", "mechanism", "evidence")):
            raise ValueError("complete contraindication pharmacology required")
    found_interactions = deepcopy([row for row in interactions if row["other"] in medications])
    found_contraindications = deepcopy([row for row in contraindications if row["condition"] in conditions])
    issues = bool(found_interactions or found_contraindications)
    return {"status": "safety_issues_identified" if issues else "no_supplied_issues_identified", "drug": drug,
            "interactions": found_interactions, "contraindications": found_contraindications, "unresolved": [],
            "safe": False if issues else None, "clinical_recommendation": False}
