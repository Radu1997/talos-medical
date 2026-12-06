"""Synthetic peritoneal cohort variation and conservative source-backed exclusions."""

import hashlib, uuid

LABEL = 'Simulated clinical symptoms of bowel obstruction'
SOURCE = 'https://dailymed.nlm.nih.gov/dailymed/getFile.cfm?setid=aa27acbd-d117-4350-aeee-17bc2e2c0ca4'


def augment(row):
    """Add a reproducible synthetic condition to about a third of peritoneal lineages."""
    if not row.get('synthetic') or row.get('provenance', {}).get('family') != 'peritoneal':
        return row
    lineage = str(row['provenance']['lineage_id'])
    if int(hashlib.sha256(('peritoneal-obstruction-v1:' + lineage).encode()).hexdigest()[:8], 16) % 3:
        return row
    bundle = row['bundle']
    entries = bundle.setdefault('entry', [])
    if any(e.get('resource', {}).get('code', {}).get('text') == LABEL for e in entries):
        return row
    patient = next((e for e in entries if e.get('resource', {}).get('resourceType') == 'Patient'), None)
    if not patient:
        raise ValueError('Synthetic case has no patient')
    uid = str(uuid.uuid5(uuid.NAMESPACE_URL, 'onkorag:obstruction:' + lineage))
    entries.append(
        {
            'fullUrl': 'urn:uuid:' + uid,
            'resource': {
                'resourceType': 'Condition',
                'id': uid,
                'meta': {'tag': [{'system': 'urn:onkorag:data-origin', 'code': 'synthetic-simulation'}]},
                'clinicalStatus': {
                    'coding': [
                        {
                            'system': 'http://terminology.hl7.org/CodeSystem/condition-clinical',
                            'code': 'active',
                        }
                    ]
                },
                'verificationStatus': {
                    'coding': [
                        {
                            'system': 'http://terminology.hl7.org/CodeSystem/condition-ver-status',
                            'code': 'confirmed',
                        }
                    ]
                },
                'code': {'text': LABEL},
                'subject': {'reference': patient.get('fullUrl') or 'Patient/' + patient['resource']['id']},
                'note': [
                    {
                        'text': 'Invented cohort scenario, not an observed clinical finding. Label safety reference: '
                        + SOURCE
                    }
                ],
            },
        }
    )
    return row


def safety_facts(bundle):
    results = []
    for e in bundle.get('entry', []):
        r = e.get('resource', {})
        code = r.get('code', {})
        text = str(code.get('text', '')).lower()
        status = r.get('clinicalStatus', {}).get('coding', [])
        active = not status or any(x.get('code') in ('active', 'recurrence', 'relapse') for x in status)
        verification = r.get('verificationStatus', {}).get('coding', [])
        confirmed = not any(x.get('code') in ('refuted', 'entered-in-error') for x in verification)
        if (
            r.get('resourceType') == 'Condition'
            and active
            and confirmed
            and ('bowel obstruction' in text or 'bowel involvement' in text)
        ):
            results.append(
                {
                    'finding': code.get('text'),
                    'reference': e.get('fullUrl') or 'Condition/' + str(r.get('id', '')),
                    'source': SOURCE,
                }
            )
    return results


def forbidden_bevacizumab(profile, label):
    return bool(
        profile.get('family') == 'peritoneal'
        and profile.get('bevacizumab_exclusion_findings')
        and 'bevacizumab' in label.get('drug', '').lower()
    )
