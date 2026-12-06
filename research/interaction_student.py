"""Distill fixed-sequence Boltz contacts/affinity; never optimize patient sequence."""

import hashlib, json, math, os
from pathlib import Path
import numpy as np

AA = 'ACDEFGHIKLMNPQRSTVWY'
SCHEMA = 'boltz-interaction-student-v1'


def labels(report):
    sequence = report.get('teacher_input', {}).get('protein_sequence', '')
    structure = report.get('structure', {})
    backbone = structure.get('backbone', [])
    ligand = structure.get('ligand_atoms', [])
    if report.get('prediction_status') != 'completed' or not sequence or not backbone or not ligand:
        raise ValueError('Completed teacher structure, fixed sequence and ligand atoms required')
    partner_chains = (
        {'B', 'C'} if report.get('teacher_input', {}).get('partner_kind') == 'antibody_fab' else {'B'}
    )
    if any(r.get('chain') != 'A' for r in backbone) or any(
        r.get('chain') not in partner_chains for r in ligand
    ):
        raise ValueError('Unexpected chains in teacher complex')
    indices = [r['residue'] - 1 for r in backbone]
    if len(indices) != len(sequence) or sorted(indices) != list(range(len(sequence))):
        raise ValueError('Teacher residue coverage differs from supplied sequence')
    codes = dict(
        zip('ALA CYS ASP GLU PHE GLY HIS ILE LYS LEU MET ASN PRO GLN ARG SER THR VAL TRP TYR'.split(), AA)
    )
    for r in backbone:
        if codes.get(r['amino_acid']) != sequence[r['residue'] - 1]:
            raise ValueError('Teacher sequence mismatch')
    ligand_xyz = np.asarray([r['xyz'] for r in ligand], dtype=float)
    ordered = sorted(backbone, key=lambda r: r['residue'])
    xyz = np.asarray([r['xyz'] for r in ordered], dtype=float)
    if not np.isfinite(xyz).all() or not np.isfinite(ligand_xyz).all():
        raise ValueError('Invalid coordinates')
    distances = np.linalg.norm(xyz[:, None, :] - ligand_xyz[None, :, :], axis=2).min(1)
    confidence = np.asarray(
        [r.get('plddt') if r.get('plddt') is not None else np.nan for r in ordered], dtype=float
    )
    if not np.isfinite(confidence).all():
        raise ValueError('Missing residue confidence')
    # CIF pLDDT is normalized to [0,100] by the parser.
    affinity = report.get('affinity', {}).get('affinity_probability_binary')
    if affinity is not None and (
        not isinstance(affinity, (int, float)) or not math.isfinite(affinity) or not 0 <= affinity <= 1
    ):
        raise ValueError('Invalid affinity probability')
    return sequence, (distances <= 8.0).astype('float32'), (confidence / 100).astype('float32'), affinity


def features(sequence, smiles):
    from rdkit import Chem
    from rdkit.Chem import rdFingerprintGenerator

    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError('Invalid ligand SMILES')
    fingerprint = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=128).GetFingerprintAsNumPy(mol)
    rows = []
    for i, aa in enumerate(sequence):
        if aa not in AA:
            raise ValueError('Unsupported protein residue')
        local = np.zeros(20, dtype='float32')
        for residue in sequence[max(0, i - 4) : i + 5]:
            local[AA.index(residue)] += 1
        local /= local.sum()
        onehot = np.asarray([float(a == aa) for a in AA])
        rows.append(
            np.concatenate(
                [onehot, local, fingerprint, [i / max(1, len(sequence) - 1), len(sequence) / 5000.0]]
            )
        )
    return np.asarray(rows, dtype='float32')


def partner_features(sequence, teacher_input):
    if teacher_input.get('partner_kind') != 'antibody_fab':
        return features(sequence, teacher_input['smiles'])
    chains = teacher_input['antibody_chains']
    if set(chains) != {'heavy', 'light'}:
        raise ValueError('Antibody chains missing')
    fingerprint = np.zeros(128, dtype='float32')
    for chain in (chains['heavy'], chains['light']):
        if not chain or any(a not in AA for a in chain):
            raise ValueError('Invalid antibody sequence')
        for i in range(len(chain) - 2):
            fingerprint[int(hashlib.sha256(chain[i : i + 3].encode()).hexdigest()[:8], 16) % 128] += 1
    fingerprint /= max(1.0, fingerprint.sum())
    rows = []
    for i, aa in enumerate(sequence):
        local = np.zeros(20, dtype='float32')
        for residue in sequence[max(0, i - 4) : i + 5]:
            local[AA.index(residue)] += 1
        local /= local.sum()
        rows.append(
            np.concatenate(
                [
                    [float(a == aa) for a in AA],
                    local,
                    fingerprint,
                    [i / max(1, len(sequence) - 1), len(sequence) / 5000.0],
                ]
            )
        )
    return np.asarray(rows, dtype='float32')


def model():
    from torch import nn

    return nn.Sequential(nn.Linear(170, 64), nn.ReLU(), nn.Linear(64, 32), nn.ReLU(), nn.Linear(32, 3))


def update(report, checkpoint, *, training, episode_id, device='cpu'):
    import torch
    from onkorag.research.atomic_io import write_json

    checkpoint = Path(checkpoint)
    report_dir = checkpoint.parent / 'reports'
    result_path = report_dir / (hashlib.sha256(episode_id.encode()).hexdigest() + '.json')
    if result_path.exists():
        return json.loads(result_path.read_text())
    try:
        sequence, contacts, confidence, affinity = labels(report)
        x = torch.tensor(partner_features(sequence, report['teacher_input']), device=device)
    except (ValueError, KeyError, ImportError) as exc:
        return {'status': 'waiting_for_teacher', 'reason': str(exc), 'updated': False, 'scope': SCHEMA}
    torch.manual_seed(123)
    net = model().to(device)
    optimizer = torch.optim.Adam(net.parameters(), lr=0.001)
    steps = 0
    seen = []
    if checkpoint.exists():
        ck = torch.load(checkpoint, map_location=device, weights_only=True)
        if ck.get('schema') != SCHEMA:
            raise ValueError('Incompatible interaction student')
        net.load_state_dict(ck['weights'])
        optimizer.load_state_dict(ck['optimizer'])
        steps = ck['updates']
        seen = ck.get('episodes', [])
    training = training and episode_id not in seen

    def loss():
        logits = net(x)
        contact = torch.nn.functional.binary_cross_entropy_with_logits(
            logits[:, 0], torch.tensor(contacts, device=device)
        )
        conf = torch.nn.functional.mse_loss(logits[:, 1].sigmoid(), torch.tensor(confidence, device=device))
        binding = logits[:, 2].mean()
        bind = (
            torch.nn.functional.binary_cross_entropy_with_logits(
                binding, torch.tensor(float(affinity), device=device)
            )
            if affinity is not None
            else binding * 0
        )
        return contact + 0.25 * conf + bind, logits, contact, conf, bind

    net.eval()
    with torch.no_grad():
        before, prior, cl, pl, bl = loss()
        before_value = float(before)
    predictions = prior.sigmoid().detach().cpu().numpy()
    if training:
        net.train()
        optimizer.zero_grad()
        objective, *_ = loss()
        objective.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
        optimizer.step()
        steps += 1
        checkpoint.parent.mkdir(parents=True, exist_ok=True)
        tmp = checkpoint.with_suffix('.tmp')
        torch.save(
            {
                'schema': SCHEMA,
                'weights': net.state_dict(),
                'optimizer': optimizer.state_dict(),
                'updates': steps,
                'episodes': seen + [episode_id],
            },
            tmp,
        )
        os.replace(tmp, checkpoint)
    result = {
        'status': 'distilled' if training else 'heldout_evaluation',
        'updated': training,
        'updates': steps,
        'loss_before_update': before_value,
        'loss_components': {
            'contact_bce': float(cl),
            'plddt_mse': float(pl),
            'teacher_affinity_bce': float(bl),
        },
        'teacher_binding_probability': affinity,
        'student_binding_probability': float(prior[:, 2].mean().sigmoid()) if affinity is not None else None,
        'student_residue_contacts_before_update': predictions[:, 0].tolist(),
        'teacher_residue_contacts': contacts.tolist(),
        'protein_sha256': hashlib.sha256(sequence.encode()).hexdigest(),
        'label_source': 'Boltz model output',
        'coordinate_source': 'Teacher CIF; student predicts contact/confidence, not coordinates',
        'scope': 'Teacher agreement, not measured binding or treatment efficacy',
        'sequence_modified': False,
    }
    write_json(result_path, result)
    return result
