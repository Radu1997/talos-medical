"""One immutable clinical fact projection for every field, hypothesis and study."""

from dataclasses import asdict
import re


def patient_facts(case):
    state = asdict(case)
    keys = (
        'icd10',
        'icdo3_morphology',
        't',
        'n',
        'm',
        'uicc_stage',
        'grading',
        'age_at_dx',
        'biomarkers',
        'prior_therapies',
        'patho_findings',
        'measurements',
    )
    return {k: state[k] for k in keys if state.get(k) not in (None, {}, [], '')}


def missing_known_facts(answer, facts):
    """Conservative direct missingness claims; not a clinical entailment scorer."""
    clauses = re.split(r'[.!?;\n]|\bbut\b|\bhowever\b', answer.casefold())
    checks = {
        'age': (('age_at_dx',), r'age'),
        'stage': (('uicc_stage', 't', 'n', 'm'), r'(?:tumou?r |tnm |ajcc )?stage'),
        'biomarker': (('biomarkers',), r'biomarkers?(?: (?:data|results?|status))?'),
        'treatment history': (('prior_therapies',), r'(?:prior )?treatment history'),
    }
    errors = []
    for term, (keys, subject) in checks.items():
        if not any(facts.get(k) for k in keys):
            continue
        pattern = (
            r'\b'
            + subject
            + r'\s+(?:is|are|was|were|remains?|:)\s*(?:entirely |currently )?(?:missing|unknown|not (?:provided|specified|available|documented))\b'
        )
        for clause in clauses:
            if re.search(r'\b(?:not|no longer)\s+(?:missing|unknown)\b', clause):
                continue
            listed = (
                re.search(r'\b' + subject + r'\b[^;.!?]{0,90}\b(?:is|are) (?:unknown|missing)\b', clause)
                if term == 'age'
                else False
            )
            if re.search(pattern, clause) or listed:
                errors.append(term)
                break
    return errors
