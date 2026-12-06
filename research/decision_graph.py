"""Decision dependency graph and selective invalidation."""

DEPENDENCIES = {
    'diagnosis': (),
    'stage': ('diagnosis',),
    'treatment_intent': ('diagnosis', 'stage'),
    'treatment_line': ('diagnosis',),
    'candidates': ('diagnosis', 'stage', 'treatment_intent', 'treatment_line'),
    'biomarkers': (),
    'eligibility': ('candidates', 'biomarkers', 'treatment_line'),
    'regimen': ('candidates', 'eligibility'),
    'dose': ('regimen', 'eligibility'),
    'careplan': ('regimen', 'dose'),
    'narrative': ('careplan',),
}
FIELD_NODE = {
    'therapy.recommendation': 'candidates',
    'therapy.modality': 'candidates',
    'therapy.medication': 'candidates',
    'therapy.regimen': 'regimen',
    'therapy.dose': 'dose',
    'therapy.schedule': 'dose',
    'therapy.rationale': 'narrative',
    'therapy.evidence': 'narrative',
    'therapy.priority': 'eligibility',
    'therapy.clinical_review': 'eligibility',
    'CarePlan.text': 'narrative',
    'CarePlan.description': 'narrative',
    'CarePlan.contained': 'careplan',
    'CarePlan.activity': 'careplan',
}


def downstream(changed):
    unknown = set(changed) - set(DEPENDENCIES)
    if unknown:
        raise ValueError('Unknown dependency nodes: ' + ', '.join(sorted(unknown)))
    affected = set(changed)
    while True:
        new = affected | {n for n, parents in DEPENDENCIES.items() if affected.intersection(parents)}
        if new == affected:
            return affected
        affected = new


def invalidate_fields(fields, changed):
    affected = downstream(changed)
    return {
        k: v
        for k, v in fields.items()
        if FIELD_NODE.get(k, 'careplan' if k.startswith('CarePlan.activity[') else None) not in affected
    }


# All recognized patient facts are mapped to nodes; unknown keys conservatively
# invalidate the diagnosis branch so changes cannot silently retain decisions.
FACT_NODE = {
    'icd10': 'diagnosis',
    'icdo3_morphology': 'diagnosis',
    'grading': 'diagnosis',
    't': 'stage',
    'n': 'stage',
    'm': 'stage',
    'uicc_stage': 'stage',
    'biomarkers': 'biomarkers',
    'prior_therapies': 'treatment_line',
    'age_at_dx': 'eligibility',
    'measurements': 'eligibility',
    'patho_findings': 'diagnosis',
    'patient_preference': 'treatment_intent',
}
QUESTIONS = {
    'diagnosis': 'What cancer type and histology are documented?',
    'stage': 'What TNM or overall stage is documented at the decision date?',
    'treatment_intent': 'What treatment intent has been documented?',
    'treatment_line': 'What prior therapies and treatment line are documented?',
    'biomarkers': 'Which biomarker results and assay dates are documented?',
    'eligibility': 'Which eligibility, contraindication and safety findings are documented?',
    'candidates': 'Which supported treatment options match the documented disease?',
    'regimen': 'Which components belong to each supported regimen?',
    'dose': 'What source-supported dose and administration conditions apply?',
}


def snapshot(facts):
    import json

    return {k: json.dumps(v, sort_keys=True, ensure_ascii=False, default=str) for k, v in facts.items()}


def changed_fact_nodes(old, new):
    if old is None:
        return set(DEPENDENCIES)
    return {FACT_NODE.get(k, 'diagnosis') for k in set(old) | set(new) if old.get(k) != new.get(k)}


def prerequisites(facts):
    """Documented inputs, never infer stage, treatment intent or negative history."""
    return {
        'diagnosis': bool(facts.get('icd10') or facts.get('icdo3_morphology')),
        'stage': bool(facts.get('uicc_stage') or any(facts.get(x) for x in ('t', 'n', 'm'))),
        'treatment_line': bool(facts.get('prior_therapies')),
        'treatment_intent': bool(facts.get('patient_preference')),
        'biomarkers': bool(facts.get('biomarkers')),
    }


def dependency_questions(facts):
    return [
        {'node': n, 'question': QUESTIONS[n], 'status': 'documented' if present else 'missing'}
        for n, present in prerequisites(facts).items()
    ]


def order_fields(nodes):
    """Stable topological order of clinical fields; administrative fields stay first."""
    order = {n: i for i, n in enumerate(DEPENDENCIES)}
    return sorted(nodes, key=lambda n: order.get(FIELD_NODE.get(n.path), -1))
