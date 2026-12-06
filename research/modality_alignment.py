"""Index multimodal inputs by specimen, encounter and time without mixing them."""

from collections import defaultdict


def modality_index(bundle):
    groups = defaultdict(list)
    for entry in bundle.get('entry', []):
        r = entry.get('resource', {})
        kind = r.get('resourceType')
        if kind not in ('Observation', 'MolecularSequence', 'ImagingStudy', 'DiagnosticReport', 'Specimen'):
            continue
        specimen = r.get('specimen', {})
        specimen = specimen.get('reference') if isinstance(specimen, dict) else None
        encounter = r.get('encounter', {})
        encounter = encounter.get('reference') if isinstance(encounter, dict) else None
        when = r.get('effectiveDateTime') or r.get('issued') or r.get('started')
        key = (str(encounter or ''), str(specimen or ''), str(when or ''))
        groups[key].append(
            {'resource_type': kind, 'resource_id': r.get('id'), 'full_url': entry.get('fullUrl')}
        )
    return [
        {
            'encounter': a or None,
            'specimen': b or None,
            'date': c or None,
            'resources': resources,
            'alignment_status': 'explicit_reference' if b else 'specimen_unknown',
        }
        for (a, b, c), resources in sorted(groups.items())
    ]
