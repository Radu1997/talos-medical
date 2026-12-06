"""Illustrative DNA-window translation; not a transcript or a drug-binding model."""

import hashlib
import json
import re


def build(bundle):
    resources = [e.get('resource', {}) for e in bundle.get('entry', []) if isinstance(e, dict)]
    context = []
    for r in resources:
        if r.get('resourceType') not in ('Observation', 'Condition', 'DiagnosticReport'):
            continue
        code = r.get('code') or {}
        label = ' '.join(
            [str(code.get('text', ''))] + [str(c.get('display', '')) for c in code.get('coding', [])]
        )
        if not re.search(r'tnm|\bstage\b|histolog|morpholog|diagnos|pathologic.*[tnm]', label, re.I):
            continue
        value = (
            r.get('valueCodeableConcept', {}).get('text')
            or r.get('valueString')
            or r.get('valueQuantity', {}).get('value')
            or (code.get('text') if r.get('resourceType') == 'Condition' else None)
        )
        if value is not None:
            context.append({'resource_id': r.get('id'), 'field': label.strip(), 'value': str(value)[:160]})
    context.sort(key=lambda x: (x['field'], x['resource_id'] or '', x['value']))
    bases = 'TCAG'
    aa = 'FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG'
    code = {
        a + b + c: aa[i * 16 + j * 4 + k]
        for i, a in enumerate(bases)
        for j, b in enumerate(bases)
        for k, c in enumerate(bases)
    }
    windows = []
    for r in resources:
        if r.get('resourceType') != 'MolecularSequence' or r.get('type') != 'dna':
            continue
        seq = str(r.get('observedSeq') or '').upper()
        if not re.fullmatch('[ACGT]{90,10000}', seq):
            continue
        for strand, dna in [('+', seq), ('-', seq.translate(str.maketrans('ACGT', 'TGCA'))[::-1])]:
            for frame in range(3):
                translated = ''.join(code[dna[i : i + 3]] for i in range(frame, len(dna) - 2, 3))
                for fragment in translated.split('*'):
                    if len(fragment) >= 30:
                        windows.append(
                            {'id': r.get('id'), 'strand': strand, 'frame': frame, 'sequence': fragment[:300]}
                        )
    if not windows:
        return None
    # Clinical fields affect only a deterministic choice among candidates, never the sequence.
    windows.sort(key=lambda x: (x['id'] or '', x['strand'], x['frame'], x['sequence']))
    seed = json.dumps(context, sort_keys=True, separators=(',', ':')).encode()
    chosen = windows[int.from_bytes(hashlib.sha256(seed).digest()[:8], 'big') % len(windows)]
    payload = {
        'version': 1,
        'sequences': [{'protein': {'id': 'A', 'sequence': chosen['sequence'], 'msa': 'empty'}}],
    }
    return payload, {
        'source_resource': chosen['id'],
        'strand': chosen['strand'],
        'frame': chosen['frame'],
        'context': context,
        'selection': 'deterministic demo selection using available TNM and histology context',
        'interpretation': 'Six-frame genomic-window translation; unverified reading frame, transcript and protein. No ligand or patient-specific binding inferred.',
    }
