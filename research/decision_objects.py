"""Canonical, source-bound candidate decisions for care-plan compilation."""

from copy import deepcopy
from onkorag.research.medication_candidates import medication_set


def decisions_from_fields(fields, *, include_unselected=True):
    medication = fields.get('therapy.medication', {})
    candidates = medication.get('medication_candidates', [])
    decisions = []
    names = medication_set(medication.get('value'))
    if include_unselected and not names:
        names = [c.get('name') for c in candidates]
    for name in names:
        if not isinstance(name, str):
            continue
        candidate = next(
            (c for c in candidates if str(c.get('name', '')).strip().casefold() == name.strip().casefold()),
            {},
        )
        cid = candidate.get('id')
        selection = deepcopy(candidate.get('selection', {}))
        doses = []
        if cid and (
            include_unselected or fields.get('therapy.dose', {}).get('verification') == 'accepted_evidence'
        ):
            for c in fields['therapy.dose'].get('components', []):
                if c.get('medication_id') == cid and (
                    include_unselected
                    or (
                        c.get('verification') == 'accepted_evidence'
                        and c.get('value')
                        and c.get('structured_value')
                    )
                ):
                    doses.append(deepcopy(c))
        decisions.append(
            {
                'id': cid or name,
                'ingredient': name,
                'regimen_components': [name],
                'relationship': 'unknown',
                'indication': None,
                'eligibility': selection.get('status', 'unknown'),
                'eligibility_findings': selection,
                'dose_components': doses,
                'evidence': deepcopy(candidate.get('citations', medication.get('citations', []))),
                'uncertainty': deepcopy(candidate.get('uncertainty')),
                'review_status': 'requires_clinician_review',
                'dose_scope': candidate.get('dose_scope'),
                'label_context': deepcopy(candidate.get('label_context', {})),
                'unresolved': deepcopy(
                    candidate.get(
                        'unresolved',
                        ['Regimen relationships and patient-specific eligibility require review'],
                    )
                ),
            }
        )
    return decisions
