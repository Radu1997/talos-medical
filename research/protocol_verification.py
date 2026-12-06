"""Typed source-bound verification of compiled protocol doses; no NLI fragments."""

from .regimen_benchmark import make_catalog, digest


def verify(row, evidence):
    components = row.get('protocol_components')
    if not components:
        return None
    try:
        catalog = make_catalog(evidence)
    except (KeyError, StopIteration, ValueError):
        return None
    checks = []
    seen = set()
    expected_text = []
    for c in components:
        key = (c.get('regimen_id'), c.get('component_index'))
        try:
            option = catalog[key[0]]
            canonical = option['components'][key[1]]
            matched = (
                key not in seen
                and c['source_id'] == option['source_id']
                and c['source_hash'] == option['source_hash']
            )
            matched = matched and all(c.get(k) == canonical[k] for k in ('name', 'phase', 'dosage'))
            matched = matched and any(
                q.get('id') == option['source_id'] and q.get('exact_passage') == option['exact_passage']
                for q in row.get('citations', [])
            )
            expected_text.append(key[0] + ': ' + canonical['dosage']['text'])
        except (KeyError, IndexError, TypeError):
            matched = False
        seen.add(key)
        checks.append({'regimen_id': key[0], 'component_index': key[1], 'supported': bool(matched)})
    exact_display = row.get('value') == '\n'.join(expected_text)
    for c in checks:
        c['supported'] = c['supported'] and exact_display
    score = sum(c['supported'] for c in checks) / len(checks)
    return {
        'score': score,
        'claims': [
            {'entailment': float(c['supported']), 'contradiction': 0.0, 'score': float(c['supported'])}
            for c in checks
        ],
        'components': checks,
        'method': 'canonical_protocol_component_and_exact_source_verification',
        'scope': 'Reference amount/unit/route/schedule/phase only; not individualized eligibility or safety',
    }
