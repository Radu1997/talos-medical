"""Drug-first, source-bound eligibility for molecular modeling, not care-plan deletion."""

import re

from onkorag.integrations.snv_contract import normalize_snv

VERSION = 'drug-first-vep-v1'


def target_gene_symbols(target, session):
    genes = set(target.get('genes', []))
    sources = []
    if not genes:
        for accession in target.get('accessions', []):
            if not re.fullmatch(r'[A-Z0-9]{6,10}', accession):
                continue
            url = 'https://rest.uniprot.org/uniprotkb/' + accession + '.json'
            r = session.get(url, timeout=(5, 15))
            r.raise_for_status()
            for gene in r.json().get('genes', []):
                symbol = gene.get('geneName', {}).get('value')
                if symbol:
                    genes.add(symbol.upper())
            sources.append(url)
    target['genes'] = sorted(g.upper() for g in genes)
    target['gene_sources'] = sources or [target.get('source')]
    return target


def select_targets(recorded_genes, medications, evidence):
    recorded = {g.upper() for g in recorded_genes}
    matches = []
    unresolved = []
    unsupported = []
    for drug in medications:
        item = next((e for e in evidence if e.get('drug') == drug), {})
        if item.get('status') != 'retrieved':
            unresolved.append(drug)
            continue
        for t in item.get('targets', []):
            if t.get('organism') != 'Homo sapiens':
                continue
            if t.get('type') != 'SINGLE PROTEIN':
                unsupported.append({'drug': drug, 'type': t.get('type'), 'target': t.get('name')})
                continue
            genes = set(t.get('genes', []))
            if not genes:
                unresolved.append(drug)
                continue
            for gene in sorted(genes & recorded):
                matches.append(
                    {
                        'drug': drug,
                        'gene': gene,
                        'accessions': t.get('accessions', []),
                        'source': item.get('source'),
                    }
                )
    if matches:
        status, reason = (
            'eligible',
            'Recorded gene overlaps a source-identified drug target; sequence verification still required.',
        )
    elif not medications:
        status, reason = 'not_applicable', 'No medication recommendation available.'
    elif unresolved:
        status, reason = 'pending_lookup', 'Target lookup incomplete; do not discard on missing API evidence.'
    elif unsupported:
        status, reason = (
            'unsupported_mechanism',
            'No supported matching protein pair; other mechanisms need separate modeling.',
        )
    else:
        status, reason = (
            'excluded_no_recorded_target',
            'No recorded sequence gene matches the resolved drug targets.',
        )
    return {
        'version': VERSION,
        'status': status,
        'reason': reason,
        'scope': 'molecular_workflow_only',
        'matches': matches,
        'recorded_genes': sorted(recorded),
        'unresolved_drugs': sorted(set(unresolved)),
        'unsupported_targets': unsupported,
        'excluded_from_boltz': status
        in ('excluded_no_recorded_target', 'unsupported_mechanism', 'not_applicable'),
    }


def vep_transcript(resource, transcripts, session):
    """Prefer a coding consequence, then canonical annotation; retain candidate audit."""
    n = normalize_snv(resource)
    host = n['host']
    chrom = n['chromosome']
    pos = n['position']
    alt = n['alt']
    url = (
        'https://' + host + '/vep/human/region/' + str(chrom) + ':' + str(pos) + '-' + str(pos) + ':1/' + alt
    )
    r = session.get(url, params={'content-type': 'application/json', 'canonical': 1}, timeout=(5, 15))
    r.raise_for_status()
    rows = r.json()
    from onkorag.integrations.vep_response import validate_vep_response

    try:
        row = validate_vep_response(rows, n)
    except ValueError as exc:
        raise ValueError('VEP reference allele mismatch or ambiguous annotation: ' + str(exc)) from None
    from onkorag.integrations.transcript_selection import select_coding_transcript

    selected, consequence, audit = select_coding_transcript(
        transcripts, row.get('transcript_consequences', [])
    )
    audit['source'] = url
    audit['selected_transcript'] = selected['id']
    audit['consequence_terms'] = consequence.get('consequence_terms', [])
    audit['normalized_variant'] = n
    return selected, audit
