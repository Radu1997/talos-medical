"""Shared source-bound medication candidates; no inferred ingredient or dose links."""

import hashlib, json, re
from copy import deepcopy


def medication_set(value):
    values = value if isinstance(value, list) else [value]
    result = []
    seen = set()
    for item in values:
        parts = re.split(r"[\n;]+", item) if isinstance(item, str) else [item]
        for part in parts:
            if isinstance(part, str):
                part = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", part).strip()
            if not part:
                continue
            key = json.dumps(part, sort_keys=True).casefold()
            if key not in seen:
                seen.add(key)
                result.append(part)
    return result


def source_candidates(evidence):
    candidates = {}
    for source in evidence:
        if source.get('source_type') != 'synthetic_careplan':
            continue
        try:
            options = json.loads(source.get('text', '')).get('options', [])
        except (ValueError, AttributeError):
            continue
        for option in options:
            med = option.get('medication') or {}
            name = med if isinstance(med, str) else med.get('text', '')
            if not name:
                continue
            key = 'med-' + hashlib.sha256(name.strip().casefold().encode()).hexdigest()[:16]
            c = candidates.setdefault(
                key,
                {
                    'id': key,
                    'name': name,
                    'concept': deepcopy(med),
                    'sources': [],
                    'relationship': 'unspecified',
                    'eligibility': {'status': 'not_established'},
                },
            )
            c['sources'].append(
                {
                    'id': source['id'],
                    'request_id': option.get('request_id'),
                    'dosages': deepcopy(option.get('dosage', [])),
                }
            )
    return list(candidates.values())


def extract_doses(llm, candidates, bundle):
    from onkorag.agent.text_fields import parse_field_text

    components = []
    # One short, independently cached request per recorded instruction. No whole-case restart.
    for c in candidates:
        seen = set()
        for source in c['sources']:
            for instruction in source['dosages']:
                text = instruction.get('text', '')
                if not text or text in seen:
                    continue
                seen.add(text)
                if len(seen) > 4:
                    break
                if len(text) > 1800:
                    row = {
                        'value': None,
                        'citations': [],
                        'missing_reason': 'Instruction exceeds bounded extraction budget.',
                        'technical_failure': True,
                        'retryable': True,
                    }
                else:
                    answer = llm.complete_text(
                        'Which exact dose instruction is recorded for this medication? Copy the supplied instruction verbatim, including all conditions. Do not calculate, shorten or add a dose. Plain text only.',
                        '### TASK\n'
                        + json.dumps(
                            {
                                'field': 'therapy.dose',
                                'request_stage': 'medication_dose',
                                'question': 'What is the exact recorded dose instruction?',
                                'medication': c['name'],
                                'instruction': text,
                            }
                        ),
                    )
                    row = parse_field_text('therapy.dose', answer, bundle)
                    # Exact bounded extraction cannot silently drop a qualification or attach another drug.
                    if row.get('value') and ' '.join(answer.split()) != ' '.join(text.split()):
                        row.update(
                            value=None,
                            missing_reason='Dose extraction changed the source instruction.',
                            verification='rejected_changed_instruction',
                        )
                        row.pop('structured_value', None)
                    row['citations'] = [{'id': source['id']}]
                row.update(
                    medication_id=c['id'],
                    medication_name=c['name'],
                    source_id=source['id'],
                    source_instruction=text,
                    retryable=bool(row.get('technical_failure')),
                )
                components.append(row)
    return aggregate_doses(components)


def aggregate_doses(components):
    good = [c for c in components if c.get('value')]
    failed = [c for c in components if c.get('technical_failure')]
    return {
        'value': '\n'.join(c['value'] for c in good) or None,
        'components': components,
        'citations': [x for c in good for x in c.get('citations', [])],
        'missing_reason': None if good else 'No supported medication-specific dose instruction.',
        'technical_failure': bool(failed),
        'partial_progress': bool(good and len(good) < len(components)),
        'verification': 'accepted_evidence'
        if good and all(c.get('verification') == 'accepted_evidence' for c in good)
        else 'pending_citation_review',
    }


def checked_eligibility(answer, facts):
    from .clinical_contracts import audit_missingness

    return audit_missingness(answer, facts)


def reconcile_fields(fields):
    """Bind derived dose/schedule displays to accepted medications only."""
    if fields.get('_regimen_options', {}).get('value'):
        # The source-bound regimen compiler owns component/phasing relationships.
        return deepcopy(fields)
    result = deepcopy(fields)
    row = result.get('therapy.medication', {})
    names = {str(n).strip().casefold() for n in medication_set(row.get('value'))}
    dose = result.get('therapy.dose', {})
    components = deepcopy(dose.get('components', []))
    if dose.get('verification') == 'rejected_unsupported':
        for c in components:
            c.update(value=None, verification='rejected_parent_field')
    selected = [c for c in components if c.get('medication_name', '').strip().casefold() in names]
    if components:
        merged = aggregate_doses(selected)
        for key in (
            'compiled_treatment',
            'evidence_level',
            'review_status',
            'eligibility_status',
            'exploratory_study_ids',
            'conclusive_study_ids',
            'uncertainty',
            'dose_scope',
            'unresolved_requirements',
        ):
            if key in dose:
                merged[key] = deepcopy(dose[key])
        merged['excluded_components'] = [c for c in components if c not in selected]
        result['therapy.dose'] = merged
        schedules = []
        for c in selected:
            if c.get('verification') != 'accepted_evidence' or not c.get('value'):
                continue
            timing = c.get('structured_value', {}).get('timing')
            if timing:
                schedules.append(
                    {
                        'medication_id': c['medication_id'],
                        'medication_name': c['medication_name'],
                        'value': c['value'],
                        'timing': deepcopy(timing),
                        'citations': deepcopy(c.get('citations', [])),
                    }
                )
        result['therapy.schedule'] = {
            'value': '\n'.join(x['value'] for x in schedules) or None,
            'components': schedules,
            'structured_value': [x['timing'] for x in schedules],
            'citations': [c for x in schedules for c in x['citations']],
            'verification': 'accepted_evidence' if schedules else 'unresolved',
            'missing_reason': None if schedules else 'No validated timing for an accepted medication.',
            'resolution': 'derived_from_validated_medication_doses',
        }
    if components:
        for key in (
            'compiled_treatment',
            'evidence_level',
            'review_status',
            'eligibility_status',
            'exploratory_study_ids',
            'conclusive_study_ids',
            'uncertainty',
            'dose_scope',
            'unresolved_requirements',
        ):
            if key in dose:
                result['therapy.schedule'][key] = deepcopy(dose[key])
    return result
