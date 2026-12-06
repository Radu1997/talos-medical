"""Separate reference-target interactions and retrosynthesis from patient predictions."""

import hashlib
import json
import re
from pathlib import Path
import requests
from onkorag.integrations.complex_prediction import run_boltz
from onkorag.research.atomic_io import write_json

VERSION = 'reference-interactions-v1'


def medications(plan):
    resources = {r.get('id'): r for r in plan.get('contained', [])}
    names = set()
    for r in resources.values():
        if r.get('resourceType') != 'MedicationRequest':
            continue
        name = r.get('medicationCodeableConcept', {}).get('text')
        ref = r.get('medicationReference', {}).get('reference', '')
        if not name and ref.startswith('#'):
            name = resources.get(ref[1:], {}).get('code', {}).get('text')
        if isinstance(name, str) and name.strip():
            names.add(name.strip().casefold())
    return sorted(names)


def registry():
    return json.loads(
        (Path(__file__).resolve().parents[3] / 'frontend/research_drug_reference.json').read_text(
            encoding='utf8'
        )
    )


def targets(entry, drug):
    # Prodrugs require active-metabolite and activation-pathway modeling.
    if drug == 'capecitabine':
        return []
    if entry.get('molecule_type') != 'Small molecule':
        return []
    return sorted(
        {
            a
            for t in entry.get('targets', [])
            if t.get('type') == 'SINGLE PROTEIN' and t.get('organism') == 'Homo sapiens'
            for a in t.get('accessions', [])
            if re.fullmatch(r'[A-Z0-9]{6,10}', a)
        }
    )


def predict_reference(drug, entry, accession, root):
    import fcntl

    source = f'https://rest.uniprot.org/uniprotkb/{accession}.json'
    key = hashlib.sha256(json.dumps([VERSION, drug, accession, entry], sort_keys=True).encode()).hexdigest()
    dest = Path(root) / key
    dest.mkdir(parents=True, exist_ok=True)
    with (dest / 'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        report_path = dest / 'result.json'
        if report_path.exists():
            old = json.loads(report_path.read_text())
            if old.get('status') in ('completed', 'unsupported_sequence_length'):
                return old
        result = {
            'drug': drug,
            'accession': accession,
            'scope': 'reference_target_not_patient_variant',
            'sequence_source': source,
            'chemical_source': entry.get('identity_source'),
            'target_source': entry.get('source'),
            'patient_variants_applied': False,
            'limitation': 'Single-sequence reference complex; no measured binding, clinical efficacy or patient-specific inference.',
        }
        try:
            cached = dest / 'uniprot.json'
            if cached.exists():
                record = json.loads(cached.read_text())
            else:
                response = requests.get(source, timeout=(10, 45))
                response.raise_for_status()
                record = response.json()
                write_json(cached, record)
            if (
                record.get('primaryAccession') != accession
                or record.get('organism', {}).get('taxonId') != 9606
            ):
                raise ValueError('Reference accession or human species mismatch')
            seq = record.get('sequence', {}).get('value', '')
            if not re.fullmatch(r'[ACDEFGHIKLMNPQRSTVWY]{20,800}', seq):
                result.update(
                    status='unsupported_sequence_length',
                    reason='Requires standard full sequence of 20-800 residues within this GPU budget; no arbitrary truncation.',
                )
            else:
                payload = {
                    'version': 1,
                    'sequences': [
                        {'protein': {'id': 'A', 'sequence': seq, 'msa': 'empty'}},
                        {'ligand': {'id': 'B', 'smiles': entry['smiles']}},
                    ],
                    'properties': [{'affinity': {'binder': 'B'}}],
                }
                inp = dest / 'complex.yaml'
                if inp.exists() and json.loads(inp.read_text()) != payload:
                    raise ValueError('Cached complex input mismatch')
                inp.write_text(json.dumps(payload), encoding='utf8')
                execution = run_boltz(inp, dest, timeout=3600)
                result.update(status=execution['status'], execution=execution)
                if execution['status'] == 'completed':
                    from onkorag.integrations.boltz_cif import read_boltz_cif

                    structures = list(dest.rglob('complex_model_0.cif'))
                    if len(structures) != 1:
                        raise ValueError('Expected one complex structure')
                    result['structure'] = read_boltz_cif(structures[0], antibody=False)
                    if not result['structure'].get('ligand_atoms'):
                        raise ValueError('Complex output contains no parsed ligand atoms')
                    for name, pattern in [
                        ('confidence', 'confidence_*_model_0.json'),
                        ('affinity', 'affinity_*.json'),
                    ]:
                        files = list(dest.rglob(pattern))
                        result[name] = json.loads(files[0].read_text()) if len(files) == 1 else {}
        except Exception as exc:
            result.update(status='failed', reason=type(exc).__name__ + ': ' + str(exc)[:250])
        write_json(report_path, result)
        return result


def enrich(plan, patient_prediction, root):
    entries = registry()
    results = []
    for drug in medications(plan):
        entry = entries.get(drug, {})
        ids = targets(entry, drug)
        if not ids or not entry.get('smiles'):
            results.append(
                {
                    'drug': drug,
                    'status': 'unsupported_reference_pair',
                    'reason': 'No supported direct small-molecule/single-protein pair; antibody, prodrug, nonprotein and complex mechanisms need their own inputs.',
                }
            )
        else:
            results.extend(predict_reference(drug, entry, a, root) for a in ids)
    verified = (
        not patient_prediction.get('approximation')
        and patient_prediction.get('prediction_status') == 'completed'
    )
    return {
        'version': VERSION,
        'patient_complex_available': verified,
        'status': 'assessed' if results else 'no_recommended_medication',
        'reference_interactions': results,
        'synthesis_report': 'synthesis-cases.json',
    }
