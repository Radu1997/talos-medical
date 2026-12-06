"""Source-bound experimental antibody fragments for protein-complex prediction."""

import re, requests

SOURCE = 'https://www.rcsb.org/fasta/entry/1N8Z/download'


def resolve_antibody(drug, session=requests):
    if str(drug).strip().casefold() != 'trastuzumab':
        return {
            'query': drug,
            'status': 'unresolved',
            'reason': 'No curated, source-identified antibody fragment available',
        }
    response = session.get(SOURCE, timeout=(5, 30))
    response.raise_for_status()
    records = {}
    header = None
    for line in response.text.splitlines():
        if line.startswith('>'):
            header = line
            records[header] = ''
        elif header:
            records[header] += line.strip().upper()
    found = {}
    for header, seq in records.items():
        if '|Chain A|' in header and 'Herceptin Fab' in header and 'light chain' in header:
            found['light'] = seq
        if '|Chain B|' in header and 'Herceptin Fab' in header and 'heavy chain' in header:
            found['heavy'] = seq
        if '|Chain C|' in header and 'erbB-2' in header:
            target = seq
    if set(found) != {'heavy', 'light'} or any(
        not re.fullmatch(r'[ACDEFGHIKLMNPQRSTVWY]{100,400}', s) for s in found.values()
    ):
        return {
            'query': drug,
            'status': 'unresolved',
            'reason': 'RCSB Fab chains missing or invalid',
            'source': SOURCE,
        }
    if not locals().get('target') or not re.fullmatch(r'[ACDEFGHIKLMNPQRSTVWY]{100,1000}', target):
        return {'query': drug, 'status': 'unresolved', 'reason': 'RCSB target domain absent'}
    return {
        'query': drug,
        'status': 'resolved',
        'kind': 'antibody_fab',
        'chains': found,
        'target_domain_reference': target,
        'source': SOURCE,
        'target_accession': 'P04626',
        'scope': '1N8Z Fab fragment, not full-length therapeutic antibody; no glycans or Fc',
    }
