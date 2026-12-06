"""Assemble separate, source-bound FHIR medication proposals."""

import hashlib
from copy import deepcopy
from onkorag.research.medication_candidates import medication_set


def assemble_recommendation(fields, bundle):
    if fields.get('_regimen_options', {}).get('value'):
        from onkorag.research.regimen_benchmark import assemble

        return assemble(fields, bundle)
    result = deepcopy(fields)
    patients = [
        e['resource']
        for e in bundle.get('entry', [])
        if e.get('resource', {}).get('resourceType') == 'Patient' and e['resource'].get('id')
    ]
    medication = result.get('therapy.medication', {})
    if len(patients) != 1:
        return result
    from onkorag.research.decision_objects import decisions_from_fields

    decisions = decisions_from_fields(result, include_unselected=False)
    candidates = medication.get('medication_candidates', [])
    resources = []
    activities = []
    for decision in decisions:
        name = decision['ingredient']
        candidate = next(
            (c for c in candidates if c['name'].strip().casefold() == name.strip().casefold()), None
        )
        suffix = hashlib.sha256(name.casefold().encode()).hexdigest()[:16]
        med_id = 'medication-' + suffix
        request_id = 'proposal-' + suffix
        resources.append({'resourceType': 'Medication', 'id': med_id, 'code': {'text': name}})
        request = {
            'resourceType': 'MedicationRequest',
            'id': request_id,
            'status': 'draft',
            'intent': 'proposal',
            'subject': {'reference': 'Patient/' + patients[0]['id']},
            'medicationReference': {'reference': '#' + med_id},
            'note': [
                {
                    'text': 'Recorded candidate; eligibility and relationship to other candidates not established.'
                }
            ],
        }
        if candidate and 'selection' in candidate:
            request['extension'] = [
                {
                    'url': 'urn:onkorag:candidate-selection-status',
                    'valueCode': candidate['selection']['status'],
                }
            ]
            request['note'].append({'text': 'Candidate selection: ' + candidate['selection']['status']})
        if candidate and candidate.get('dose_scope') == 'label_reference_not_individualized':
            request['note'].append(
                {
                    'text': 'Label reference regimen for review; not a patient-specific dose. Organ function, concomitant therapy, contraindications and adjustment conditions require assessment.'
                }
            )
            for citation in candidate.get('citations', []):
                if citation.get('url'):
                    request['note'].append({'text': 'Source label: ' + citation['url']})
            for context in ('indication', 'contraindications', 'warnings'):
                text = candidate.get('label_context', {}).get(context)
                if text:
                    request['note'].append({'text': context + ': ' + text})
        doses = []
        if (
            candidate
            and result.get('therapy.dose', {}).get('verification') == 'accepted_evidence'
            and result['therapy.dose'].get('value')
        ):
            for c in decision['dose_components']:
                if (
                    c.get('medication_id') == candidate['id']
                    and c.get('verification') == 'accepted_evidence'
                    and c.get('value')
                    and c.get('structured_value')
                ):
                    dose = deepcopy(c['structured_value'])
                    conditions = dose.pop('adjustment_conditions', None)
                    if conditions:
                        dose.setdefault('additionalInstruction', []).extend(
                            {'text': str(x)} for x in conditions
                        )
                    if dose not in doses:
                        doses.append(dose)
        # Distinct source regimens must not be silently combined into one prescription.
        if len(doses) == 1:
            request['dosageInstruction'] = doses
        elif doses:
            request['note'].append(
                {
                    'text': 'Multiple source dose alternatives retained in candidate records; no regimen selected.'
                }
            )
        resources.append(request)
        activities.append({'reference': {'reference': '#' + request_id}})
    if not resources:
        return result
    group_id = 'treatment-options-' + hashlib.sha256(patients[0]['id'].encode()).hexdigest()[:16]
    group = {
        'resourceType': 'RequestGroup',
        'id': group_id,
        'status': 'draft',
        'intent': 'proposal',
        'subject': {'reference': 'Patient/' + patients[0]['id']},
        'action': [
            {'title': d['ingredient'], 'resource': a['reference']} for d, a in zip(decisions, activities)
        ],
    }
    resources.append(group)
    activities = [{'reference': {'reference': '#' + group_id}}]
    result['_decision_objects'] = {'value': decisions}
    result['CarePlan.contained'] = {
        'value': resources,
        'citations': deepcopy(medication.get('citations', [])),
        'missing_reason': None,
        'resolution': 'assembled_proposal',
        'verification': 'pending_clinical_review',
    }
    for path in [
        'CarePlan.activity',
        'CarePlan.activity[extended]',
        'CarePlan.activity[extended/Therapieempfehlung]',
    ]:
        result[path] = {
            'value': deepcopy(activities),
            'missing_reason': None,
            'citations': deepcopy(medication.get('citations', [])),
            'resolution': 'assembled_proposal',
            'verification': 'pending_clinical_review',
        }
    return result
