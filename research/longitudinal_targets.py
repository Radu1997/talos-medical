"""Drug-independent simulation inputs and timepoint-specific decision records."""

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import random

VERSION = 'longitudinal-targets/v1'
TIMEPOINT = 'urn:onkorag:StructureDefinition/synthetic-timepoint-percent'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def percent(resource):
    return next(
        (
            e['valueInteger']
            for e in resource.get('extension', [])
            if e.get('url') == TIMEPOINT and 'valueInteger' in e
        ),
        None,
    )


def instant(value):
    parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed


def sequence_fixture(lineage, point):
    # Shared lineage background, cumulative neutral simulation changes. No drug
    # or answer enters this seed. These bases have no genomic coordinates.
    rng = random.Random(digest([VERSION, lineage]))
    bases = [rng.choice('ACGT') for _ in range(2048)]
    positions = rng.sample(range(2048), 101)
    for i in range(point + 1):
        j = positions[i]
        bases[j] = 'ACGT'[('ACGT'.index(bases[j]) + 1) % 4]
    return ''.join(bases)


def snapshots(row, longitudinal_bundle):
    resources = [e['resource'] for e in longitudinal_bundle.get('entry', [])]
    points = sorted({percent(r) for r in resources if percent(r) is not None})
    if not points or any(not isinstance(p, int) or not 0 <= p <= 100 for p in points):
        raise ValueError('Missing or invalid longitudinal timepoints')
    lineage = row['provenance']['lineage_id']
    original_id = row['provenance']['case_id']
    for point in points:
        dates = [
            r['effectiveDateTime'] for r in resources if percent(r) == point and r.get('effectiveDateTime')
        ]
        if not dates:
            raise ValueError('Timepoint has no decision date')
        cutoff = max(dates, key=instant)
        out = deepcopy(row)
        case_id = original_id + f'-t{point:03d}'
        entries = []
        excluded = []
        for entry in longitudinal_bundle.get('entry', []):
            r = entry['resource']
            p = percent(r)
            # A snapshot uses current trajectory measurements, never later ones.
            if p is not None and p != point:
                continue
            if r['resourceType'] in {'CarePlan', 'MedicationRequest', 'RequestGroup'}:
                excluded.append({'id': r.get('id'), 'reason': 'prior proposal excluded'})
                continue
            dates = [r[k] for k in ('effectiveDateTime', 'issued', 'recordedDate', 'authoredOn') if r.get(k)]
            dates += [
                r[k]['start'] for k in ('effectivePeriod', 'performedPeriod') if r.get(k, {}).get('start')
            ]
            if any(instant(d) > instant(cutoff) for d in dates):
                excluded.append({'id': r.get('id'), 'reason': 'future finding'})
                continue
            entries.append(deepcopy(entry))
        patient = next(e['resource']['id'] for e in entries if e['resource']['resourceType'] == 'Patient')
        dna = sequence_fixture(lineage, point)
        sid = 'sim-dna-' + digest([lineage, point])[:32]
        entries.append(
            {
                'resource': {
                    'resourceType': 'MolecularSequence',
                    'id': sid,
                    'type': 'dna',
                    'coordinateSystem': 0,
                    'patient': {'reference': 'Patient/' + patient},
                    'observedSeq': dna,
                    'meta': {
                        'tag': [{'system': 'urn:onkorag:data-status', 'code': 'unmapped-simulation-fixture'}]
                    },
                    'extension': [
                        {'url': TIMEPOINT, 'valueInteger': point},
                        {'url': 'urn:onkorag:drug-conditioned', 'valueBoolean': False},
                    ],
                }
            }
        )
        out['bundle'] = {**deepcopy(longitudinal_bundle), 'entry': entries}
        # Never carry a previous target into the next target's input.
        plan = {
            'resourceType': 'CarePlan',
            'id': 'cp-' + digest([lineage, point])[:32],
            'status': 'draft',
            'intent': 'proposal',
            'subject': {'reference': 'Patient/' + patient},
            'period': {'start': cutoff},
            'activity': [],
            'description': 'Pending timepoint-specific evidence assessment.',
        }
        out.update(careplan=plan, careplan_snapshot=deepcopy(plan), careplan_text=plan['description'])
        for key in ('target_generation', 'previous_careplan', 'toy_survival'):
            out.pop(key, None)
        out['provenance'].update(
            case_id=case_id,
            parent_case_id=original_id,
            careplan_kind='pending_timepoint_lookup',
            clinical_ground_truth=False,
        )
        out['longitudinal_generation'] = {
            'version': VERSION,
            'timepoint_percent': point,
            'decision_date': cutoff,
            'lineage_id': lineage,
            'sequence_sha256': hashlib.sha256(dna.encode()).hexdigest(),
            'sequence_role': 'unmapped simulation only; not evidence of drug sensitivity',
            'excluded_resources': excluded,
            'therapy_status': 'pending',
            'undated_findings': 'Retained as unknown timing; not verified historical availability',
            'input_sha256': digest(out['bundle']),
        }
        yield out
