"""Synthetic benchmark targets; model-selected label excerpts, simulated outcomes."""

from copy import deepcopy
import hashlib
import math
import random
import re


def toy_survival(case_id):
    seed = int(hashlib.sha256(('toy-survival-v1:' + case_id).encode()).hexdigest()[:16], 16)
    rng = random.Random(seed)
    median_months = rng.uniform(12, 84)
    death_time = rng.expovariate(math.log(2) / median_months)
    censor_time = rng.uniform(18, 72)
    return {
        'kind': 'simulated',
        'source': 'urn:onkorag:toy-survival-v1',
        'time_origin': 'synthetic diagnosis',
        'followup_months': round(min(death_time, censor_time), 2),
        'death_event': death_time <= censor_time,
        'survival_probability_24_months': round(math.exp(-math.log(2) * 24 / median_months), 4),
        'simulation_seed': seed,
        'causal_drug_effect': False,
        'parameters': {
            'median_months': median_months,
            'death_distribution': 'exponential',
            'censor_distribution': 'uniform(18,72) months',
        },
    }


def add_simulation_context(original):
    row = deepcopy(original)
    cid = row['provenance']['case_id']
    row['survival_outcome'] = toy_survival(cid)
    entries = row['bundle']['entry']
    for entry in entries:
        resource = entry.get('resource', {})
        if resource.get('resourceType') != 'MolecularSequence':
            continue
        sequence = resource.get('observedSeq')
        if not sequence:
            continue
        if (
            not isinstance(sequence, str)
            or not re.fullmatch('[ACGTNacgtn-]+', sequence)
            or not sequence.replace('-', '')
        ):
            raise ValueError(f'{cid}: unsupported DNA sequence symbols; no automatic replacement')
        normalized = sequence.upper().replace('-', '')
        if normalized != sequence:
            resource.setdefault('extension', []).extend(
                [
                    {'url': 'urn:onkorag:original-aligned-observed-sequence', 'valueString': sequence},
                    {
                        'url': 'urn:onkorag:sequence-normalization',
                        'valueString': 'Uppercase and remove alignment gap markers; reference coordinates unchanged.',
                    },
                ]
            )
            resource['observedSeq'] = normalized
    if not any(
        e.get('resource', {}).get('resourceType') == 'MolecularSequence' and e['resource'].get('observedSeq')
        for e in entries
    ):
        pid = next(e['resource']['id'] for e in entries if e['resource'].get('resourceType') == 'Patient')
        rng = random.Random(int(hashlib.sha256(('toy-dna:' + cid).encode()).hexdigest()[:16], 16))
        entries.append(
            {
                'resource': {
                    'resourceType': 'MolecularSequence',
                    'id': 'toy-dna',
                    'type': 'dna',
                    'coordinateSystem': 0,
                    'patient': {'reference': 'Patient/' + pid},
                    'observedSeq': ''.join(rng.choices('ACGT', k=512)),
                    'meta': {
                        'tag': [{'system': 'urn:onkorag:sequence-origin', 'code': 'iid-random-test-fixture'}]
                    },
                }
            }
        )
    return row


def clinical_input(bundle):
    """Compact dated clinical values; omit source prose and sequence strings."""

    def code(c):
        if not isinstance(c, dict):
            return c
        return c.get('text') or '; '.join(
            str(x.get('display') or x.get('code', '')) for x in c.get('coding', [])
        )

    def val(r):
        for key, value in r.items():
            if key.startswith('value'):
                if key == 'valueCodeableConcept':
                    return code(value)
                if key == 'valueQuantity':
                    return str(value.get('value')) + ' ' + str(value.get('unit', value.get('code', '')))
                return value
        return None

    conditions, observations = [], []
    for entry in bundle.get('entry', []):
        r = entry.get('resource', {})
        if r.get('resourceType') == 'Condition':
            conditions.append({'diagnosis': code(r.get('code', {})), 'stage': r.get('stage', [])})
        elif r.get('resourceType') == 'Observation':
            name = code(r.get('code', {}))
            if any(t in str(name).lower() for t in ('sequence', 'survival', 'death', 'followup')):
                continue
            item = {'name': name, 'date': r.get('effectiveDateTime'), 'value': val(r)}
            if r.get('component'):
                item['components'] = [
                    {'name': code(c.get('code', {})), 'value': val(c)} for c in r['component']
                ]
            observations.append(item)
    series = {}
    for item in observations:
        series.setdefault(str(item['name']), []).append(
            [item['date'], item['value'], item.get('components', [])]
        )
    return {'conditions': conditions, 'longitudinal_observations': series}


def validate_choice(raw, sources):
    source = sources.get(raw.get('source_id'))
    quote = raw.get('dose_quote')
    if not source or not source.get('drug'):
        raise ValueError('Model selected an unknown drug source')
    if not isinstance(quote, str) or len(quote) < 10 or quote not in source.get('dosage_excerpt', ''):
        raise ValueError('Dose must be an exact published label passage')
    if not re.search(r'\d', quote) or not re.search(r'\b(?:mg|mcg|microgram|milligram|g)\b', quote, re.I):
        raise ValueError('Dose passage must include a numeric amount and unit')
    if not isinstance(raw.get('rationale'), str) or not raw['rationale'].strip():
        raise ValueError('Missing selection rationale')
    return source


def compact_history(history):
    """Lossless constant-column factoring; date precision reduced to days."""
    series = {}
    for name, observations in history.get('longitudinal_observations', {}).items():
        rows = []
        for date, value, components in observations:
            row = {'date': date[:10] if isinstance(date, str) else None, 'value': value}
            row.update({c['name']: c['value'] for c in components})
            if 'age' in name.lower() and value is not None:
                try:
                    if float(value) > 100:
                        row['value'] = 'unknown: source age units unresolved'
                except (ValueError, TypeError):
                    pass
            if row not in rows:
                rows.append(row)
        keys = sorted({k for r in rows for k in r})
        constants = {
            k: rows[0].get(k) for k in keys if rows and all(r.get(k) == rows[0].get(k) for r in rows)
        }
        varying = [k for k in keys if k not in constants]
        series[name] = {'fixed': {k: v for k, v in constants.items() if v is not None}}
        if varying:
            series[name].update(columns=varying, rows=[[r.get(k) for k in varying] for r in rows])
    return {'conditions': history.get('conditions', []), 'series': series}


def apply_target(row, choice, source, model):
    row = add_simulation_context(row)
    choice = deepcopy(choice)
    raw_model_rationale = choice['rationale']
    import json

    try:
        indication = json.loads(source.get('text', '{}')).get('indication_excerpt', '')
    except (ValueError, TypeError):
        indication = ''
    choice['rationale'] = 'Toy drug scenario selected by the model; patient eligibility is unverified. ' + (
        'Published indication excerpt: ' + indication[:1600]
        if indication
        else 'No verified indication passage retained.'
    )
    cid = row['provenance']['case_id']
    pid = next(
        e['resource']['id'] for e in row['bundle']['entry'] if e['resource'].get('resourceType') == 'Patient'
    )
    plan = row['careplan']
    med_id, group_id = 'toy-medication', 'toy-regimen'
    med = {
        'resourceType': 'MedicationRequest',
        'id': med_id,
        'status': 'draft',
        'intent': 'proposal',
        'subject': {'reference': 'Patient/' + pid},
        'medicationCodeableConcept': {'text': source['drug']},
        'dosageInstruction': [
            {
                'text': choice['dose_quote'],
                'extension': [
                    {'url': 'urn:onkorag:exact-published-dose-text', 'valueString': choice['dose_quote']}
                ],
            }
        ],
        'extension': [{'url': 'urn:onkorag:source', 'valueUrl': source['url']}],
        'note': [{'text': choice['rationale']}],
    }
    group = {
        'resourceType': 'RequestGroup',
        'id': group_id,
        'status': 'draft',
        'intent': 'proposal',
        'subject': {'reference': 'Patient/' + pid},
        'code': {'text': 'Systemic therapy toy target'},
        'action': [{'title': source['drug'], 'resource': {'reference': '#' + med_id}}],
    }
    # Preserve the previous target separately, not mixed into the new recommendation.
    row['previous_careplan'] = deepcopy(plan)
    plan['contained'] = [
        r
        for r in plan.get('contained', [])
        if r.get('resourceType') not in {'MedicationRequest', 'RequestGroup'}
    ] + [med, group]
    plan['activity'] = [{'reference': {'reference': '#' + group_id}}]
    plan['description'] = f"Toy target: {source['drug']}. {choice['rationale']}"
    plan['note'] = [
        {'text': choice['rationale']},
        {'text': f"[{source['id']}] {source['url']}\n{choice['dose_quote']}"},
    ]
    outcome = toy_survival(cid)
    row['survival_outcome'] = outcome
    plan.setdefault('extension', []).append(
        {
            'url': 'urn:onkorag:toy-survival-24-months',
            'valueDecimal': outcome['survival_probability_24_months'],
        }
    )
    row['careplan_snapshot'] = deepcopy(plan)
    row['careplan_text'] = (
        f"{source['drug']}\n{choice['dose_quote']}\n{choice['rationale']}\nSimulated 24-month survival probability: {outcome['survival_probability_24_months']}"
    )
    row['target_generation'] = {
        'model': model,
        'source_id': source['id'],
        'source_url': source['url'],
        'dose_kind': 'published_regimen_excerpt_not_individualized',
        'eligibility': 'not_clinically_validated',
        'target_kind': 'model_selected_toy_scenario',
        'generation_version': 2,
        'raw_model_rationale_unverified': raw_model_rationale,
        'raw_choice': choice,
    }
    if not any(
        e.get('resource', {}).get('resourceType') == 'MolecularSequence' for e in row['bundle']['entry']
    ):
        rng = random.Random(int(hashlib.sha256(('toy-dna:' + cid).encode()).hexdigest()[:16], 16))
        row['bundle']['entry'].append(
            {
                'resource': {
                    'resourceType': 'MolecularSequence',
                    'id': 'toy-dna',
                    'type': 'dna',
                    'coordinateSystem': 0,
                    'patient': {'reference': 'Patient/' + pid},
                    'observedSeq': ''.join(rng.choices('ACGT', k=512)),
                    'meta': {
                        'tag': [{'system': 'urn:onkorag:sequence-origin', 'code': 'iid-random-test-fixture'}]
                    },
                }
            }
        )
    row['provenance']['clinical_ground_truth'] = False
    row['provenance']['careplan_kind'] = 'model_selected_toy_target'
    return row
