"""Compile review-only treatment proposals from a study preference and matching labels.

The study ranks an experimental arm; a separate exact drug-label source supplies
regimen information. Neither makes the label dose patient-specific.
"""

from copy import deepcopy
import hashlib, json, re
from .exploratory_decision import verified_decision
from .clinical_contracts import norm, candidate_selection, facts_index
from .regimen_dosage import dose_passages, component_dosage

FIELDS = (
    'therapy.medication',
    'therapy.recommendation',
    'therapy.regimen',
    'therapy.dose',
    'therapy.schedule',
    'therapy.rationale',
)
VERSION = 'source-bound-study-treatment-v1'


def preferred_arm(studies):
    selected = []
    for s in studies:
        d = verified_decision(s)
        if d is None:
            continue
        arm = {'provisional_prefer_exposed': '1', 'provisional_prefer_comparator': '0'}.get(d['decision'])
        if arm is None:
            continue
        name = s.get('protocol', {}).get('benchmark_registration', {}).get('arms', {}).get(arm)
        if isinstance(name, str) and name.strip():
            selected.append((name.strip(), s, d))
    if not selected:
        return None, 'No verified directional study preference'
    if len({norm(x[0]) for x in selected}) != 1:
        return None, 'Studies favor different treatment options; no automatic selection'
    return selected[0], None


def _label_instruction(label, drug_names=()):
    text = label.get('dosage_excerpt', '')
    if not isinstance(text, str):
        return None
    # Keep the full instruction, never the previously truncated peer dose.
    parts = list(dose_passages(text, budget=20000).values())
    parts.sort(key=lambda part: norm(label.get('drug', '')) not in norm(part))
    for part in parts:
        if len(part) > 1800 or part.rstrip().endswith((',', ':', ';')):
            continue
        # Adjustment-specific alternatives require patient facts; retain them as context instead.
        if re.search(r'impairment|reduce|reduction|patients with|if |pediatric', part, re.I):
            continue
        try:
            structured, missing = component_dosage(part)
        except ValueError:
            continue
        if 'route' not in structured:
            continue
        if not re.search(r'daily|weekly|monthly|every\s+\d|days?\s+\d|per day', part, re.I):
            continue
        # A label sentence describing another named drug must not lend its dose.
        name = norm(label.get('drug', ''))
        if not name:
            continue
        if re.search(r'in combination with|when used with', part, re.I):
            continue
        if any(
            norm(other) != name and re.search(r'(?<!\w)' + re.escape(norm(other)) + r'(?!\w)', norm(part))
            for other in drug_names
            if norm(other)
        ):
            continue
        return {'text': part, 'structured': structured, 'missing': missing}
    return None


def label_receptor_checks(label, facts):
    """Check only explicit label receptor requirements; never infer missing biology."""
    indication = label['indication']
    normalized = norm(indication)
    index = facts_index(facts)
    checks = []
    # A requirement stated for one alternative indication is not universal.
    branches = [
        norm(p)
        for p in re.split(r'(?<=[.!?])\s+|,\s+or\s+(?=(?:HR|Hormone receptor))', indication, flags=re.I)
        if re.search(r'cancer|tumou?r|carcinoma', p, re.I)
    ]

    def universal(pattern):
        return bool(branches) and all(re.search(pattern, b) for b in branches)

    def state(rows):
        values = {
            v
            for row in rows
            for v in ('positive', 'negative')
            if re.search(r'(?<!\w)' + v + r'(?!\w)', str(row['value']).casefold())
        }
        return next(iter(values)) if len(values) == 1 else 'conflicting' if values else 'unknown'

    def receptor(name, rows):
        report = facts.get('receptor_assessment')
        if report:
            return report.get(name, 'unknown'), [
                r for r in report['observations'] if r['kind'].startswith(name)
            ]
        return state(rows), rows

    def check(concept, expected, actual, rows):
        checks.append(
            {
                'criterion': concept + ' ' + expected,
                'status': 'unknown'
                if actual == 'unknown'
                else 'conflicting'
                if actual == 'conflicting'
                else 'met'
                if actual == expected
                else 'unmet',
                'observed': actual,
                'facts': rows,
                'source_id': label['id'],
                'exact_passage': indication,
                'scope': 'explicit receptor check only; not complete eligibility',
            }
        )

    for required in ('negative', 'positive'):
        if universal(r'(?<!\w)her2 ' + required + r'(?!\w)'):
            rows = index.get('her2_ihc', []) + index.get('her2_fish', [])
            actual, rows = receptor('HER2', rows)
            check(
                'HER2',
                required,
                actual if actual in {'positive', 'negative', 'conflicting'} else 'unknown',
                rows,
            )
    if universal(r'(?<!\w)hr positive(?!\w)|hormone receptor positive'):
        e, er = receptor('ER', index.get('er', []))
        p, pr = receptor('PR', index.get('pr', []))
        actual = (
            'conflicting'
            if 'conflicting' in (e, p)
            else 'positive'
            if 'positive' in (e, p)
            else 'negative'
            if e == p == 'negative'
            else 'unknown'
        )
        check('HR', 'positive', actual, er + pr)
    return checks


def compile_treatment(studies, sources, facts):
    if any(
        s.get('protocol', {}).get('benchmark_registration', {}).get('parent_version')
        == 'regimen-treatment-demo-v2'
        for s in studies
    ):
        from .regimen_benchmark import compile_regimens

        return compile_regimens(studies, sources, facts)
    preferred, reason = preferred_arm(studies)
    audit = {'version': VERSION, 'status': 'blocked', 'reason': reason}
    if preferred is None:
        return {}, audit
    name, study, decision = preferred
    if decision['policy'].get('populate_treatment_candidates') is not True:
        return {}, {**audit, 'reason': 'Treatment candidate compilation disabled in study policy'}
    labels = [
        s
        for s in sources
        if s.get('source_type') == 'drug_label'
        and norm(s.get('drug', '')) == norm(name)
        and s.get('id')
        and isinstance(s.get('dosage_excerpt'), str)
        and isinstance(s.get('indication'), str)
        and s['indication'].strip()
    ]
    # Exact identity and original complete source; retrieval similarity cannot establish identity.
    labels.sort(key=lambda s: (str(s.get('source_date', '')), str(s['id'])), reverse=True)
    if not labels:
        return {}, {
            **audit,
            'reason': 'No matching drug-label record; study preference alone cannot supply a regimen',
            'preferred_drug': name,
        }
    label = labels[0]
    instruction = _label_instruction(
        label, [s.get('drug', '') for s in sources if s.get('source_type') == 'drug_label']
    )
    receptor_checks = label_receptor_checks(label, facts)
    if any(c['status'] in {'unmet', 'conflicting'} for c in receptor_checks):
        return {}, {
            **audit,
            'reason': 'Explicit drug-label receptor requirement contradicts patient facts',
            'preferred_drug': name,
            'receptor_checks': receptor_checks,
        }
    name = label['drug']
    cid = 'med-' + hashlib.sha256(norm(name).encode()).hexdigest()[:16]
    sid = 'study:' + study['sqlite_execution']['execution_id']
    study_citation = {
        'id': sid,
        'exact_passage': decision['evidence_passage'],
        'role': 'provisional_arm_preference',
    }
    label_citation = {
        'id': label['id'],
        'source_type': 'drug_label',
        'source_date': label.get('source_date'),
        'url': label.get('url', label.get('source')),
        'exact_passage': label['indication'],
        'source_field': 'indication',
        'role': 'label_context',
    }
    contexts = {
        k: label.get(k, '') for k in ('indication', 'dosage_excerpt', 'contraindications', 'warnings')
    }
    candidate = {
        'id': cid,
        'name': name,
        'concept': {'text': name},
        'relationship': 'not_established',
        'citations': [study_citation, label_citation],
        'uncertainty': deepcopy(decision),
        'criteria': deepcopy(label.get('criteria', [])),
        'criteria_complete': label.get('criteria_complete') is True,
        'label_context': contexts,
        'label_receptor_checks': receptor_checks,
        'eligibility': {'status': 'not_established'},
        'dose_scope': 'label_reference_not_individualized',
        'study_rank': 'provisional_preference',
        'unresolved': [
            'Patient-specific indication and eligibility',
            'Combination components and regimen relationships',
            'Organ function, interactions and dose adjustments',
            'Clinician review',
        ],
    }
    evaluated = candidate_selection([candidate], facts, sources)[0]
    if evaluated['selection']['status'] == 'excluded' or any(
        c.get('status') == 'conflicting' for c in evaluated['selection']['criteria']
    ):
        return {}, {
            **audit,
            'reason': 'Known eligibility exclusion or conflicting facts',
            'preferred_drug': name,
            'selection': evaluated['selection'],
        }
    base = {
        'verification': 'accepted_evidence',
        'compiled_treatment': VERSION,
        'evidence_level': 'source_bound_provisional_candidate',
        'review_status': 'requires_clinician_review',
        'eligibility_status': evaluated['selection']['status'],
        'exploratory_study_ids': [sid],
        'conclusive_study_ids': [],
        'uncertainty': [deepcopy(decision)],
        'dose_scope': 'label_reference_not_individualized',
        'unresolved_requirements': deepcopy(candidate['unresolved']),
    }

    def field(value, citations):
        return {**deepcopy(base), 'value': value, 'citations': deepcopy(citations)}

    identity_citation = {
        **label_citation,
        'exact_passage': name,
        'source_field': 'drug',
        'role': 'medication_identity',
    }
    fields = {
        'therapy.medication': {
            **field(name, [study_citation, identity_citation]),
            'medication_candidates': [evaluated],
        },
        'therapy.recommendation': field(
            f'Provisional study-ranked option for review: {name}. Patient-specific suitability, combination requirements and dose adjustments remain to be checked.',
            [study_citation, label_citation],
        ),
        'therapy.regimen': field(
            f'{name}: label regimen for review; no complete combination regimen or patient-specific schedule is asserted. '
            + label['indication'],
            [label_citation],
        ),
        'therapy.rationale': field(
            'The executed synthetic comparison provisionally prioritizes this study arm; the matching label supplies regimen details. This does not establish individual eligibility. '
            + decision['evidence_passage'],
            [study_citation, label_citation],
        ),
    }
    if instruction:
        dose_cite = {
            **label_citation,
            'exact_passage': instruction['text'],
            'source_field': 'dosage_excerpt',
            'role': 'exact_label_dose',
        }
        dose_value = 'Label reference dose (not individualized): ' + instruction['text']
        component = {
            **field(dose_value, [dose_cite]),
            'medication_id': cid,
            'medication_name': name,
            'source_id': label['id'],
            'source_instruction': instruction['text'],
            'structured_value': instruction['structured'],
            'structured_missing': instruction['missing'],
            'label_context': contexts,
            'retryable': False,
        }
        fields['therapy.dose'] = {
            **field(dose_value, [dose_cite]),
            'components': [component],
            'partial_progress': False,
        }
        fields['therapy.schedule'] = {
            **field(dose_value, [dose_cite]),
            'structured_value': [instruction['structured']['timing']],
            'components': [
                {
                    'medication_id': cid,
                    'medication_name': name,
                    'value': dose_value,
                    'timing': instruction['structured']['timing'],
                    'citations': [dose_cite],
                }
            ],
        }
    else:
        for path in ('therapy.dose', 'therapy.schedule'):
            fields[path] = {
                **deepcopy(base),
                'value': None,
                'citations': [],
                'missing_reason': 'No complete, unambiguous medication-specific reference dose instruction; no dose inferred.',
            }
    return fields, {
        'version': VERSION,
        'status': 'compiled_for_review',
        'preferred_drug': name,
        'source_id': label['id'],
        'study_id': sid,
        'dose_populated': instruction is not None,
        'reason': None,
        'eligibility': evaluated['selection'],
        'receptor_checks': receptor_checks,
        'dose_scope': 'label_reference_not_individualized',
    }
