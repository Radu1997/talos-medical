"""GRCh37/GRCh38 SNV -> VEP transcript -> exact peptide/UniProt -> AlphaFold mapping.

Shows reference structure context, not a predicted drug-bound or mutant fold.
"""

import hashlib
import json
import math
from pathlib import Path
import re
from urllib.parse import urlparse
import requests


PDB_RESIDUE_MAP = {
    'ALA': 'A',
    'ARG': 'R',
    'ASN': 'N',
    'ASP': 'D',
    'CYS': 'C',
    'GLN': 'Q',
    'GLU': 'E',
    'GLY': 'G',
    'HIS': 'H',
    'ILE': 'I',
    'LEU': 'L',
    'LYS': 'K',
    'MET': 'M',
    'PHE': 'F',
    'PRO': 'P',
    'SER': 'S',
    'THR': 'T',
    'TRP': 'W',
    'TYR': 'Y',
    'VAL': 'V',
}


class VariantStructureAdapter:
    def __init__(self, cache):
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)

    def get(self, url, params=None, text=False):
        if urlparse(url).hostname not in {
            'grch37.rest.ensembl.org',
            'rest.ensembl.org',
            'rest.uniprot.org',
            'alphafold.ebi.ac.uk',
        }:
            raise ValueError('Unexpected structure-source host')
        key = hashlib.sha256((url + json.dumps(params, sort_keys=True)).encode()).hexdigest()
        path = self.cache / (key + ('.txt' if text else '.json'))
        if path.exists():
            raw = path.read_text(encoding='utf-8')
            return raw if text else json.loads(raw)
        r = requests.get(url, params=params, timeout=30)
        r.raise_for_status()
        value = r.text if text else r.json()
        path.write_text(value if text else json.dumps(value), encoding='utf-8')
        return value

    def map_sequence(self, variant, assembly):
        """Verify the translated sequence without requiring existing fold coordinates."""
        return self.map(variant, assembly, require_structure=False)

    def map(self, variant, assembly, require_structure=True):
        if assembly in ('GRCh37', 'GRCh37/hg19'):
            expected_assembly = 'GRCh37'
            host = 'grch37.rest.ensembl.org'
        elif assembly in ('GRCh38', 'GRCh38/hg38'):
            expected_assembly = 'GRCh38'
            host = 'rest.ensembl.org'
        else:
            return {
                'status': 'unmapped',
                'reason': 'Only explicitly supported GRCh37 or GRCh38 coordinates can be mapped.',
            }
        chrom = str(variant.get('chromosome', ''))
        if chrom.startswith('chr'):
            chrom = chrom[3:]
        ref, alt = variant.get('ref', ''), variant.get('alt', '')
        gene = variant.get('gene', '')
        pos = variant.get('position')
        if not re.fullmatch(r'(?:[1-9]|1[0-9]|2[0-2]|X|Y)', chrom):
            return {'status': 'unmapped', 'reason': 'Only canonical chromosome SNVs supported.'}
        if isinstance(pos, bool) or not isinstance(pos, int) or pos < 1:
            return {'status': 'unmapped', 'reason': 'Only canonical chromosome SNVs supported.'}
        if (
            not isinstance(ref, str)
            or not isinstance(alt, str)
            or ref not in list('ACGT')
            or alt not in list('ACGT')
            or ref == alt
        ):
            return {'status': 'unmapped', 'reason': 'Only canonical chromosome SNVs supported.'}
        if not isinstance(gene, str) or not gene or gene != gene.upper():
            return {'status': 'unmapped', 'reason': 'Only canonical chromosome SNVs supported.'}
        url = f'https://{host}/vep/human/region/{chrom}:{pos}-{pos}:1/{alt}'
        rows = self.get(url, {'content-type': 'application/json', 'canonical': 1, 'protein': 1, 'uniprot': 1})
        if not isinstance(rows, list) or len(rows) != 1:
            return {'status': 'unmapped', 'reason': 'VEP locus, assembly, strand or allele mismatch.'}
        row = rows[0]
        if (
            row.get('assembly_name') != expected_assembly
            or row.get('seq_region_name') != chrom
            or row.get('start') != pos
            or row.get('end') != pos
            or row.get('strand') != 1
            or row.get('allele_string') != f'{ref}/{alt}'
        ):
            return {'status': 'unmapped', 'reason': 'VEP locus, assembly, strand or allele mismatch.'}
        canonical = []
        others = []
        for t in row.get('transcript_consequences', []):
            if t.get('canonical'):
                canonical.append(t)
            else:
                others.append(t)
        ordered = canonical + others
        for t in ordered:
            if t.get('gene_symbol') != gene:
                continue
            transcript_id = t.get('transcript_id')
            protein_id = t.get('protein_id')
            if not transcript_id or not protein_id:
                continue
            ps = t.get('protein_start')
            pe = t.get('protein_end')
            if (
                isinstance(ps, bool)
                or isinstance(pe, bool)
                or not isinstance(ps, int)
                or not isinstance(pe, int)
            ):
                continue
            if ps != pe or ps < 1:
                continue
            amino_acids = t.get('amino_acids', '')
            if not isinstance(amino_acids, str) or '/' not in amino_acids:
                continue
            aa_parts = amino_acids.split('/')
            if len(aa_parts) != 2 or len(aa_parts[0]) != 1 or len(aa_parts[1]) != 1:
                continue
            ref_aa = aa_parts[0]
            swissprot = t.get('swissprot')
            if not isinstance(swissprot, list) or not swissprot:
                continue
            peptide_resp = self.get(
                f'https://{host}/sequence/id/' + protein_id,
                {'content-type': 'application/json', 'type': 'protein'},
            )
            if not isinstance(peptide_resp, dict):
                continue
            peptide = peptide_resp.get('seq')
            if not isinstance(peptide, str) or not peptide:
                continue
            for entry in swissprot:
                u = self.get('https://rest.uniprot.org/uniprotkb/' + entry + '.json')
                if not isinstance(u, dict):
                    continue
                seq_obj = u.get('sequence')
                if not isinstance(seq_obj, dict):
                    continue
                useq = seq_obj.get('value')
                if not isinstance(useq, str) or not useq:
                    continue
                if peptide.rstrip('*') != useq:
                    continue
                accession = u.get('primaryAccession')
                if not isinstance(accession, str) or not accession:
                    continue
                if not require_structure:
                    if ps > len(useq) or useq[ps - 1] != ref_aa:
                        continue
                    if not t.get('canonical'):
                        continue
                    return {
                        'status': 'mapped_reference_sequence',
                        'assembly': expected_assembly,
                        'variant': variant,
                        'gene': gene,
                        'patient_specific': False,
                        'structure_kind': 'canonical_reference_sequence',
                        'transcript_id': transcript_id,
                        'protein_id': protein_id,
                        'uniprot': accession,
                        'reference_protein': useq,
                        'residue': ps,
                        'amino_acids': amino_acids,
                        'sequence_verified': True,
                        'coordinates': [],
                        'codons': t.get('codons'),
                        'strand': t.get('strand'),
                        'sources': [
                            url,
                            f'https://{host}/sequence/id/' + protein_id,
                            'https://rest.uniprot.org/uniprotkb/' + accession,
                        ],
                        'interpretation': 'Exact canonical peptide identity verified. Fold prediction is a separate step.',
                    }
                models = self.get('https://alphafold.ebi.ac.uk/api/prediction/' + accession)
                if not isinstance(models, list):
                    continue
                for model in models:
                    if not isinstance(model, dict):
                        continue
                    if model.get('uniprotAccession') != accession:
                        continue
                    if model.get('uniprotSequence') != useq:
                        continue
                    if model.get('uniprotStart') != 1 or model.get('uniprotEnd') != len(useq):
                        continue
                    pdb_url = model.get('pdbUrl')
                    if not isinstance(pdb_url, str) or not pdb_url.startswith('https://alphafold.ebi.ac.uk/'):
                        continue
                    residue = ps
                    if residue > len(peptide):
                        continue
                    if peptide[residue - 1] != ref_aa:
                        continue
                    pdb = self.get(pdb_url, text=True)
                    coords = []
                    ok = True
                    expected_num = 1
                    for line in pdb.splitlines():
                        if not line.startswith('ATOM'):
                            continue
                        if line[12:16].strip() != 'CA':
                            continue
                        if line[21] != 'A':
                            continue
                        resname = line[17:20].strip()
                        if resname not in PDB_RESIDUE_MAP:
                            ok = False
                            break
                        try:
                            resnum = int(line[22:26])
                            x = float(line[30:38])
                            y = float(line[38:46])
                            z = float(line[46:54])
                            plddt = float(line[60:66])
                        except ValueError:
                            ok = False
                            break
                        if resnum != expected_num:
                            ok = False
                            break
                        if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
                            ok = False
                            break
                        if not math.isfinite(plddt) or plddt < 0 or plddt > 100:
                            ok = False
                            break
                        coords.append(
                            {
                                'residue': resnum,
                                'chain': 'A',
                                'amino_acid': PDB_RESIDUE_MAP[resname],
                                'xyz': [x, y, z],
                                'plddt': plddt,
                            }
                        )
                        expected_num += 1
                    if not ok or not coords:
                        continue
                    target = None
                    for c in coords:
                        if c['residue'] == residue:
                            target = c
                            break
                    if target is None:
                        continue
                    if target['amino_acid'] != ref_aa:
                        continue
                    return {
                        'status': 'mapped_reference_structure',
                        'assembly': expected_assembly,
                        'variant': variant,
                        'gene': gene,
                        'patient_specific': False,
                        'structure_kind': 'canonical_reference_prediction',
                        'transcript_id': transcript_id,
                        'protein_id': protein_id,
                        'uniprot': accession,
                        'reference_protein': useq,
                        'residue': residue,
                        'amino_acids': amino_acids,
                        'codons': t.get('codons'),
                        'strand': t.get('strand'),
                        'coordinates': coords,
                        'sources': [
                            url,
                            f'https://{host}/sequence/id/' + protein_id,
                            'https://rest.uniprot.org/uniprotkb/' + accession,
                            pdb_url,
                        ],
                        'interpretation': 'Canonical reference coordinates only; not mutant, patient-specific, binding, or efficacy inference.',
                    }
        return {
            'status': 'unmapped',
            'reason': 'No exact transcript/UniProt/reference structure match. Noncoding variants cannot be assigned a protein residue by this adapter.',
        }


def structure_svg(mapping):
    if mapping.get('status') != 'mapped_reference_structure':
        return ''
    points = mapping['coordinates']
    residue = mapping['residue']
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 340" role="img" aria-label="Reference protein backbone in three projections">'
    ]
    for panel, (a, b, label) in enumerate([(0, 1, 'XY'), (0, 2, 'XZ'), (1, 2, 'YZ')]):
        lo = [min(p['xyz'][k] for p in points) for k in (a, b)]
        hi = [max(p['xyz'][k] for p in points) for k in (a, b)]
        scale = 250 / max(hi[0] - lo[0], hi[1] - lo[1], 1)
        xy = [
            (panel * 300 + 25 + (p['xyz'][a] - lo[0]) * scale, 40 + (p['xyz'][b] - lo[1]) * scale)
            for p in points
        ]
        parts.append(f'<text x="{panel * 300 + 25}" y="20">{label} reference backbone</text>')
        for i in range(1, len(points)):
            if (
                points[i]['chain'] != points[i - 1]['chain']
                or points[i]['residue'] != points[i - 1]['residue'] + 1
            ):
                continue
            color = '#2463a6' if points[i]['plddt'] >= 70 else '#d49a32'
            parts.append(
                f'<line x1="{xy[i - 1][0]:.1f}" y1="{xy[i - 1][1]:.1f}" x2="{xy[i][0]:.1f}" y2="{xy[i][1]:.1f}" stroke="{color}" stroke-width="1.5"/>'
            )
        for p, (x, y) in zip(points, xy):
            if p['residue'] == residue:
                parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="#d92332"/>')
    parts.append(
        f'<text x="25" y="330">Red: mapped residue {residue}. Blue: pLDDT ≥70; amber: lower confidence. No drug-bound or mutant structure.</text></svg>'
    )
    return ''.join(parts)
