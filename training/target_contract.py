"""Missing annotation is not a negative label; doses remain medication-bound."""

from .field_scores import (
    Resources,
    medications,
    matched_score,
    concept_score,
    dose_parts,
    schedule,
    references,
)


def audit_targets(reference, plan, bundle):
    index = Resources(plan, bundle)
    meds = medications(plan, index)
    bound = [
        {'concept': m['concept'], 'dosages': m['dosages']} for m in meds if m['concept'] and m['dosages']
    ]
    result = dict(reference)
    audit = {}
    unresolved = any(not m['concept'] for m in meds) or any(
        not r['valid'] and ('activity' in r['path'] or 'medicationReference' in r['path'])
        for r in references(plan, index)
    )
    for path, value in reference.items():
        status = 'known' if value not in (None, [], {}, '') else 'missing_annotation'
        if unresolved and path in {'therapy.medication', 'therapy.dose', 'therapy.schedule'}:
            status = 'unresolved_reference'
        audit[path] = {'status': status, 'scored': status == 'known'}
    for path in ['therapy.dose', 'therapy.schedule']:
        if bound:
            result[path] = {'medication_doses': bound}
            audit[path] = {'status': 'known', 'scored': True}
    return {p: v for p, v in result.items() if audit[p]['scored']}, audit


def generated_doses(row):
    groups = {}
    if row.get('protocol_components'):
        return [
            {'concept': {'text': c['name']}, 'dosages': [c['dosage']]} for c in row['protocol_components']
        ]
    for c in row.get('components', []):
        if not c.get('value') or c.get('verification') not in (None, 'accepted_evidence'):
            continue
        name = c.get('medication_name')
        dose = c.get('structured_value') or ({'timing': c['timing']} if c.get('timing') else None)
        if name and dose:
            groups.setdefault(name, []).append(dose)
    return [{'concept': {'text': name}, 'dosages': ds} for name, ds in groups.items()]


def bound_score(path, generated, target):
    details = []

    def compare(a, b):
        if not concept_score(a['concept'], b['concept']):
            return 0.0

        def phase(x, y):
            if 'schedule' in path:
                sx, sy = schedule(x.get('timing')), schedule(y.get('timing'))
                return float(sx is not None and sy is not None and sx == sy)
            parts = dose_parts(x, y)
            # Missing target components are unscored, not asserted absent.
            keys = ['amount', 'unit', 'denominator'] if y.get('doseAndRate') else []
            if y.get('route'):
                keys.append('route')
            if y.get('timing'):
                keys.append('schedule')
            if any(
                k in y for k in ['additionalInstruction', 'adjustment_conditions', 'maxDosePerAdministration']
            ):
                keys.append('adjustment_conditions')
            if not keys:
                return 0.0
            score = sum(parts[k] for k in keys) / len(keys)
            if y.get('doseAndRate') and not all(parts[k] for k in ['amount', 'unit', 'denominator']):
                score = 0.0
            if (
                x.get('sequence') is not None
                and y.get('sequence') is not None
                and x['sequence'] != y['sequence']
            ):
                score = 0.0
            details.append(
                {'medication': a['concept'], 'parts': parts, 'scored_components': keys, 'score': score}
            )
            return score

        return matched_score(a['dosages'], b['dosages'], phase)[0]

    score = matched_score(generated, target, compare)[0]
    return score, details
