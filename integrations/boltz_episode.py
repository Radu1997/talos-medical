"""Opt-in local Boltz predictions from synthetic patient and careplan data."""

import json, re, sys, os
from pathlib import Path
from onkorag.integrations.complex_prediction import prepare_boltz, run_boltz
from onkorag.integrations.verify_complex import verify_runtime_context
from onkorag.conformal.adaptive_domains import structure_uncertainty


def reference_demo(case_id, output_dir, policy, reason, bundle=None):
    """Dispatch an artificial peptide from a recorded DNA window, without a ligand."""
    dest = Path(output_dir) / case_id
    dest.mkdir(parents=True, exist_ok=True)
    from onkorag.integrations.boltz_window_demo import build

    candidate = build(bundle or {})
    if candidate is None:
        report = structure_uncertainty(None, policy)
        report.update(
            {
                'approximation': True,
                'prediction_scope': 'dna_window_demo_not_verified',
                'reason': 'No usable DNA window for illustrative translation; ' + reason,
            }
        )
        return report
    payload, provenance = candidate
    inp = dest / 'reference-demo.json'
    inp.write_text(json.dumps(payload, indent=2), encoding='utf8')
    execution = run_boltz(inp, dest)
    files = list(dest.rglob('confidence_*_model_0.json')) if execution.get('status') == 'completed' else []
    confidence = json.loads(files[0].read_text(encoding='utf8')) if len(files) == 1 else {}
    report = structure_uncertainty({'status': execution.get('status'), 'confidence': confidence}, policy)
    report.update(
        {
            'approximation': True,
            'prediction_scope': 'dna_window_demo_not_verified',
            'input_provenance': provenance,
            'reason': reason,
            'execution': execution,
            'teacher_scope': 'Artificial DNA-window peptide only; no verified protein, ligand, binding or treatment evidence',
        }
    )
    if execution.get('status') == 'completed':
        from onkorag.integrations.boltz_cif import read_boltz_cif

        structures = list(dest.rglob('*model_0.cif'))
        if len(structures) == 1:
            report['structure'] = read_boltz_cif(structures[0], antibody=False)
    return report


def predict_case(case_id, bundle, careplan, output_dir, policy):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', str(case_id)):
        raise ValueError('Invalid case ID')
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'frontend'))
    from molecular_runtime import runtime_context

    report = structure_uncertainty(None, policy)
    try:
        try:
            context = runtime_context(bundle, careplan)
        except Exception as exc:
            if os.getenv('ONKORAG_BOLTZ_APPROXIMATE') == '1':
                return reference_demo(
                    case_id,
                    output_dir,
                    policy,
                    'Patient context lookup failed: ' + type(exc).__name__,
                    bundle,
                )
            raise
        eligibility = context.get('drug_first', {})
        report['drug_first'] = eligibility
        if eligibility and eligibility.get('status') != 'eligible':
            if os.getenv('ONKORAG_BOLTZ_APPROXIMATE') == '1':
                return reference_demo(case_id, output_dir, policy, eligibility['reason'], bundle)
            report['reason'] = eligibility['reason']
            report['prediction_status'] = eligibility['status']
            return report
        verification = verify_runtime_context(context, select_first=True)
        if verification['status'] != 'matched':
            if os.getenv('ONKORAG_BOLTZ_APPROXIMATE') == '1':
                return reference_demo(case_id, output_dir, policy, verification['reason'], bundle)
            report['reason'] = verification['reason']
            report['input_diagnostics'] = [
                {
                    'gene': t.get('gene'),
                    'transcript': t.get('transcript'),
                    'reason': t.get('reason'),
                    'vep': t.get('vep'),
                    'variant_status': t.get('variant_mapping', {}).get('status'),
                    'variant_reason': t.get('variant_mapping', {}).get('reason'),
                }
                for t in context.get('reference_transcripts', [])
            ]
            return report
        candidate = verification['candidate']
        dest = Path(output_dir) / case_id
        dest.mkdir(parents=True, exist_ok=True)
        inp = dest / 'input.yaml'
        antibody = candidate.get('partner_kind') == 'antibody_fab'
        if antibody:
            from onkorag.integrations.complex_prediction import antibody_payload

            expected = antibody_payload(candidate['protein_sequence'], candidate['antibody_chains'])
        else:
            ligand = {'status': 'resolved', 'smiles': candidate['smiles'], 'cid': candidate['pubchem_cid']}
            expected = {
                'version': 1,
                'sequences': [
                    {'protein': {'id': 'A', 'sequence': candidate['protein_sequence'], 'msa': 'empty'}},
                    {'ligand': {'id': 'B', 'smiles': candidate['smiles']}},
                ],
                'properties': [{'affinity': {'binder': 'B'}}],
            }
        if inp.exists():
            if json.loads(inp.read_text(encoding='utf8')) != expected:
                raise ValueError('Cached input changed')
        elif antibody:
            inp.write_text(json.dumps(expected, indent=2), encoding='utf8')
        else:
            prepare_boltz(candidate['protein_sequence'], ligand, True, inp, predict_affinity=True)
        execution = run_boltz(inp, dest)
        files = list(dest.rglob('confidence_*_model_0.json')) if execution['status'] == 'completed' else []
        confidence = json.loads(files[0].read_text(encoding='utf8')) if len(files) == 1 else {}
        report = structure_uncertainty({'status': execution['status'], 'confidence': confidence}, policy)
        if execution['status'] == 'completed':
            from onkorag.integrations.boltz_cif import read_boltz_cif

            structures = list(dest.rglob('*model_0.cif'))
            if len(structures) == 1:
                report['structure'] = read_boltz_cif(structures[0], antibody=antibody)
        affinity_files = list(dest.rglob('affinity_*.json')) if execution['status'] == 'completed' else []
        report['drug_first'] = eligibility
        report['affinity'] = json.loads(affinity_files[0].read_text()) if len(affinity_files) == 1 else {}
        report['teacher_input'] = {
            'protein_sequence': candidate['protein_sequence'],
            'partner_kind': 'antibody_fab' if antibody else 'small_molecule',
            **(
                {'antibody_chains': candidate['antibody_chains']}
                if antibody
                else {'smiles': candidate['smiles']}
            ),
        }
        report['pair_selection'] = {k: v for k, v in verification.items() if k != 'candidate'}
        report['teacher_scope'] = 'Boltz predicted structure and affinity; not measured binding'
        report['execution'] = execution
        report['verification'] = {
            k: v for k, v in candidate.items() if k not in ('protein_sequence', 'smiles', 'antibody_chains')
        }
        return report
    except (ValueError, OSError, RuntimeError) as e:
        report['reason'] = str(e)[:300]
        return report
    except Exception as e:
        report['reason'] = 'Lookup or prediction failed: ' + type(e).__name__
        return report
