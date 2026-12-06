"""Verify a mapped coding SNV against Ensembl and a small molecule target against ChEMBL."""

import re
import requests


def verify_runtime_context(context, session=requests, *, select_first=False):
    candidates = []
    for transcript in context.get('reference_transcripts', []):
        variant = transcript.get('variant_mapping', {})
        tid = transcript.get('transcript', '')
        protein = variant.get('protein_sequence', '')
        if (
            variant.get('status') != 'single_snv_applied'
            or not re.fullmatch(r'ENST\d+', tid)
            or not re.fullmatch(r'[ACDEFGHIKLMNPQRSTVWY]{20,5000}', protein)
        ):
            continue
        lookup = f'https://grch37.rest.ensembl.org/lookup/id/{tid}'
        info = session.get(lookup, params={'content-type': 'application/json', 'expand': 1}, timeout=(5, 15))
        info.raise_for_status()
        translation = info.json().get('Translation', {}).get('id', '')
        if not re.fullmatch(r'ENSP\d+', translation):
            continue
        url = f'https://grch37.rest.ensembl.org/xrefs/id/{translation}'
        r = session.get(url, params={'content-type': 'application/json'}, timeout=(5, 15))
        r.raise_for_status()
        accessions = {
            x.get('primary_id')
            for x in r.json()
            if x.get('dbname') in ('Uniprot/SWISSPROT', 'Uniprot/SPTREMBL')
        }
        for antibody in context.get('antibodies', []):
            if antibody.get('status') != 'resolved' or antibody.get('target_accession') not in accessions:
                continue
            evidence = [
                e
                for e in context.get('target_evidence', [])
                if e.get('drug', '').casefold() == str(antibody.get('query', '')).casefold()
                and e.get('status') == 'retrieved'
            ]
            if not any(
                t.get('type') == 'SINGLE PROTEIN'
                and t.get('organism') == 'Homo sapiens'
                and antibody['target_accession'] in t.get('accessions', [])
                for e in evidence
                for t in e.get('targets', [])
            ):
                continue
            chains = antibody.get('chains', {})
            if set(chains) != {'heavy', 'light'} or any(
                not re.fullmatch(r'[ACDEFGHIKLMNPQRSTVWY]{100,400}', s) for s in chains.values()
            ):
                continue
            domain = antibody.get('target_domain_reference', '')
            variant_pos = variant.get('protein_position')
            matches = []
            if len(domain) < 100 or len(domain) > len(protein):
                continue
            for start in range(len(protein) - len(domain) + 1):
                mismatch = [
                    i for i, (a, b) in enumerate(zip(protein[start : start + len(domain)], domain)) if a != b
                ]
                if not mismatch or (
                    len(mismatch) == 1
                    and isinstance(variant_pos, int)
                    and start + mismatch[0] + 1 == variant_pos
                ):
                    matches.append(start)
            if len(matches) != 1:
                continue
            start = matches[0]
            domain_protein = protein[start : start + len(domain)]
            candidates.append(
                {
                    'protein_sequence': domain_protein,
                    'partner_kind': 'antibody_fab',
                    'antibody_chains': chains,
                    'transcript': tid,
                    'uniprot': [antibody['target_accession']],
                    'drug': antibody['query'],
                    'sources': [
                        transcript.get('source'),
                        variant.get('source'),
                        lookup,
                        url,
                        antibody['source'],
                        evidence[0].get('source'),
                    ],
                    'target_domain_start_residue': start + 1,
                    'variant_in_target_domain': start + 1 <= variant_pos <= start + len(domain)
                    if isinstance(variant_pos, int)
                    else None,
                    'limitation': '1N8Z-aligned extracellular target domain and Fab fragment; full haplotype, antibody Fc and glycosylation are not represented.',
                }
            )
        for chemical in context.get('chemicals', []):
            if chemical.get('status') != 'resolved' or not chemical.get('smiles'):
                continue
            for evidence in context.get('target_evidence', []):
                if (
                    evidence.get('drug', '').casefold() != str(chemical.get('query', '')).casefold()
                    or evidence.get('status') != 'retrieved'
                ):
                    continue
                for target in evidence.get('targets', []):
                    shared = accessions.intersection(target.get('accessions', []))
                    if (
                        target.get('type') == 'SINGLE PROTEIN'
                        and target.get('organism') == 'Homo sapiens'
                        and shared
                    ):
                        candidates.append(
                            {
                                'protein_sequence': protein,
                                'smiles': chemical['smiles'],
                                'transcript': tid,
                                'uniprot': sorted(shared),
                                'drug': chemical['query'],
                                'pubchem_cid': chemical.get('cid'),
                                'sources': [
                                    transcript.get('source'),
                                    variant.get('source'),
                                    lookup,
                                    url,
                                    chemical.get('source'),
                                    evidence.get('source'),
                                ],
                                'limitation': 'One SNV applied to canonical reference; phase, isoform and complete patient sequence remain unverified.',
                            }
                        )
    candidates = list(
        {
            (c['transcript'], c['protein_sequence'], c.get('smiles', ''), c.get('drug', '').casefold()): c
            for c in candidates
        }.values()
    )
    candidates.sort(key=lambda c: (c['drug'].casefold(), c['transcript']))
    if select_first and candidates:
        return {
            'status': 'matched',
            'candidate': candidates[0],
            'selection': 'First verified pair in drug/transcript lexical order; remaining pairs not predicted',
            'verified_pair_count': len(candidates),
        }
    if len(candidates) != 1:
        return {
            'status': 'unresolved',
            'reason': f'Expected one unambiguous transcriptÃ¢â‚¬â€œdrug target match, found {len(candidates)}.',
        }
    return {'status': 'matched', 'candidate': candidates[0]}
