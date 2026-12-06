"""Provenance-aware chemical lookup and opt-in Boltz input preparation."""

import json, re, subprocess, shutil, os
from pathlib import Path
from urllib.parse import quote
import requests

PUBCHEM = 'https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound'


def resolve_drug(name, session=requests):
    name = str(name).strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 .+()/-]{0,99}", name):
        raise ValueError('Invalid drug name')
    url = PUBCHEM + '/name/' + quote(name, safe='') + '/cids/JSON'
    r = session.get(url, timeout=(5, 30), allow_redirects=False)
    r.raise_for_status()
    ids = r.json().get('IdentifierList', {}).get('CID', [])
    if len(ids) != 1:
        return {
            'status': 'ambiguous' if ids else 'unresolved',
            'query': name,
            'candidate_cids': ids[:25],
            'source': url,
        }
    return resolve_cid(ids[0], session=session, query=name)


def resolve_cid(cid, session=requests, query=None):
    if not str(cid).isdigit() or int(cid) <= 0:
        raise ValueError('Invalid PubChem CID')
    url = PUBCHEM + '/cid/' + str(int(cid)) + '/property/MolecularFormula,InChIKey,IsomericSMILES/JSON'
    r = session.get(url, timeout=(5, 30), allow_redirects=False)
    r.raise_for_status()
    entries = r.json().get('PropertyTable', {}).get('Properties', [])
    if len(entries) != 1:
        return {'status': 'unresolved', 'source': url}
    x = entries[0]
    smiles = x.get('SMILES') or x.get('IsomericSMILES')
    if not smiles:
        return {'status': 'unresolved', 'source': url, 'reason': 'No isomeric SMILES returned'}
    return {
        'status': 'resolved',
        'query': query,
        'cid': x['CID'],
        'formula': x.get('MolecularFormula'),
        'inchikey': x.get('InChIKey'),
        'smiles': smiles,
        'source': url,
        'interpretation': 'Chemical identity candidate; verify active ingredient, salt, stereochemistry and target.',
    }


def audit_sequence(resource):
    ref = resource.get('referenceSeq', {})
    ext = resource.get('extension', [])
    tags = [x.get('url', '') for x in ext]
    return {
        'sequence_id': resource.get('id'),
        'genome_build': ref.get('genomeBuild'),
        'sequence_length': len(resource.get('observedSeq', '')),
        'window_start': ref.get('windowStart'),
        'window_end': ref.get('windowEnd'),
        'gene_tags': [x.get('valueString') for x in ext if x.get('url') == 'urn:onkorag:gene'],
        'missing': [
            'verified spliced coding transcript',
            'exon coordinates and strand',
            'coding frame',
            'sequence-to-structure residue alignment',
        ],
        'status': 'genomic_window_not_verified_cds',
        'source': resource.get('meta', {}).get('source'),
    }


def prepare_boltz(protein, ligand, target_verified, out, *, predict_affinity=False):
    if not target_verified:
        raise ValueError('An independently verified drug target and sequence mapping are required')
    seq = str(protein).upper().strip()
    if not re.fullmatch('[ACDEFGHIKLMNPQRSTVWY]{20,5000}', seq):
        raise ValueError(
            'Protein must contain 20ÃƒÆ’Ã†â€™Ãƒâ€šÃ‚Â¢ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â€šÂ¬Ã…Â¡Ãƒâ€šÃ‚Â¬ÃƒÆ’Ã‚Â¢ÃƒÂ¢Ã¢â‚¬Å¡Ã‚Â¬Ãƒâ€¦Ã¢â‚¬Å“5000 standard amino acids'
        )
    if ligand.get('status') != 'resolved' or not ligand.get('smiles'):
        raise ValueError('Resolve and verify a small-molecule ligand first')
    # JSON is valid YAML and avoids unsafe string interpolation.
    payload = {
        'version': 1,
        'sequences': [
            {'protein': {'id': 'A', 'sequence': seq, 'msa': 'empty'}},
            {'ligand': {'id': 'B', 'smiles': ligand['smiles']}},
        ],
    }
    if predict_affinity:
        payload['properties'] = [{'affinity': {'binder': 'B'}}]
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        raise FileExistsError('Prediction input already exists')
    out.write_text(json.dumps(payload, indent=2), encoding='utf8')
    return {
        'status': 'prepared_not_run',
        'input_path': str(out),
        'pubchem_cid': ligand['cid'],
        'msa': 'single sequence; reduced accuracy',
        'scope': 'predicted complex; not validated binding or clinical efficacy',
    }


def antibody_payload(protein, chains):
    if not re.fullmatch(r'[ACDEFGHIKLMNPQRSTVWY]{20,5000}', protein):
        raise ValueError('Invalid target protein')
    if set(chains) != {'heavy', 'light'} or any(
        not re.fullmatch(r'[ACDEFGHIKLMNPQRSTVWY]{100,400}', v) for v in chains.values()
    ):
        raise ValueError('Invalid antibody chains')
    return {
        'version': 1,
        'sequences': [
            {'protein': {'id': 'A', 'sequence': protein, 'msa': 'empty'}},
            {'protein': {'id': 'B', 'sequence': chains['heavy'], 'msa': 'empty'}},
            {'protein': {'id': 'C', 'sequence': chains['light'], 'msa': 'empty'}},
        ],
    }


def run_boltz(input_path, output_dir, timeout=7200):
    if os.getenv('ONKORAG_REMOTE_BOLTZ_CONFIG'):
        from .remote_boltz import predict

        return predict(input_path, output_dir, timeout)
    input_path = Path(input_path)
    if input_path.suffix == '.json':
        yaml_path = input_path.with_suffix('.yaml')
        yaml_path.write_bytes(input_path.read_bytes())
        input_path = yaml_path
    binary = shutil.which('boltz')
    if not binary:
        return {'status': 'unavailable', 'reason': 'Boltz executable is not installed'}
    import tempfile

    with open(Path(tempfile.gettempdir()) / 'onkorag-boltz.lock', 'a') as lock:
        if os.name == 'posix':
            import fcntl

            fcntl.flock(lock, fcntl.LOCK_EX)
        from .gpu_reservation import reserve_structure_gpu

        with reserve_structure_gpu(timeout):
            result = subprocess.run(
                [
                    binary,
                    'predict',
                    str(input_path),
                    '--out_dir',
                    str(output_dir),
                    '--accelerator',
                    'gpu',
                    '--devices',
                    '1',
                    '--no_kernels',
                ],
                capture_output=True,
                text=True,
                timeout=timeout,
            )
    structures = list(Path(output_dir).rglob(input_path.stem + '_model_*.cif'))
    complete = result.returncode == 0 and bool(structures)
    return {
        'status': 'completed' if complete else 'failed',
        'returncode': result.returncode,
        'structure_files': len(structures),
        'reason': None if complete else 'No predicted CIF produced or process failed',
        'log_tail': (result.stdout + '\n' + result.stderr)[-3000:],
    }
