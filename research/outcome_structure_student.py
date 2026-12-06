"""Experimental outcome-conditioned structure student anchored to Boltz geometry."""

import hashlib, json, os
from pathlib import Path
import numpy as np
from .interaction_student import labels, partner_features

SCHEMA = 'boltz-coordinate-student-v1'


def weak_success(row, report, registry):
    """Exposure-matched weak proxy; no assumption that failure means non-binding."""
    if row.get('partition') != 'train':
        return None, 'held_out'
    assignment = row.get('benchmark_assignment', {})
    rid = assignment.get('treatment')
    option = registry.get('catalog', {}).get(rid, {})
    drug = str(report.get('verification', {}).get('drug', '')).casefold().strip()
    names = {str(c.get('name', '')).casefold() for c in option.get('components', [])}
    observation = row.get('study_observations', {})
    if not drug or drug not in names:
        return None, 'unmatched_exposure'
    if observation.get('response_observed') != 1:
        return None, 'no_positive_response_label'
    if not observation.get('endpoint_date') or not observation.get('endpoint_source'):
        return None, 'unprovenanced_outcome'
    return 1.0, 'synthetic_recurrence_free_proxy' if observation.get(
        'observation_provenance'
    ) == 'synthetic_observation' else 'observed_response_weak_proxy'


def update(report, row, registry, checkpoint, *, training, episode_id, device='cpu'):
    import torch
    from torch import nn
    from .atomic_io import write_json

    checkpoint = Path(checkpoint)
    report_path = checkpoint.parent / 'reports' / (hashlib.sha256(episode_id.encode()).hexdigest() + '.json')
    if report_path.exists():
        return json.loads(report_path.read_text())
    try:
        sequence, contacts, confidence, affinity = labels(report)
        x = torch.tensor(
            partner_features(sequence, report['teacher_input']), dtype=torch.float32, device=device
        )
        backbone = sorted(report['structure']['backbone'], key=lambda r: r['residue'])
        xyz = torch.tensor([r['xyz'] for r in backbone], dtype=torch.float32, device=device)
        lig = torch.tensor(
            [a['xyz'] for a in report['structure']['ligand_atoms']], dtype=torch.float32, device=device
        )
    except (ValueError, KeyError, ImportError) as exc:
        return {'status': 'waiting_for_teacher', 'updated': False, 'reason': str(exc), 'schema': SCHEMA}
    weak, provenance = weak_success(row, report, registry)
    torch.manual_seed(321)
    net = nn.Sequential(nn.Linear(170, 64), nn.ReLU(), nn.Linear(64, 32), nn.ReLU(), nn.Linear(32, 4)).to(
        device
    )
    opt = torch.optim.Adam(net.parameters(), lr=0.001)
    seen = []
    steps = 0
    if checkpoint.exists():
        ck = torch.load(checkpoint, map_location=device, weights_only=True)
        if ck['schema'] != SCHEMA:
            raise ValueError('Incompatible structure student')
        net.load_state_dict(ck['weights'])
        opt.load_state_dict(ck['optimizer'])
        seen = ck['episodes']
        steps = ck['updates']
    can_train = bool(training and row.get('partition') == 'train' and episode_id not in seen)

    def compute():
        y = net(x)
        delta = 0.5 * torch.tanh(y[:, :3])
        pred = xyz + delta
        teacher = torch.nn.functional.binary_cross_entropy_with_logits(
            y[:, 3], torch.tensor(contacts, device=device)
        )
        anchor = delta.square().mean()
        # Distances are in Angstrom; soft minimum is bounded and cannot alter sequence.
        distance = torch.cdist(pred, lig).min(dim=1).values
        contact_weights = torch.softmax(y[:, 3], dim=0)
        proximity = (contact_weights * torch.nn.functional.softplus((distance - 8.0) / 2.0)).sum()
        weak_loss = 0.05 * proximity if weak is not None and can_train else proximity * 0
        return teacher + 2 * anchor + weak_loss, pred, teacher, anchor, weak_loss

    net.eval()
    with torch.no_grad():
        loss, pred, teacher, anchor, weakloss = compute()
        before = float(loss)
    if can_train:
        net.train()
        opt.zero_grad()
        objective, *_ = compute()
        objective.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
        opt.step()
        steps += 1
        checkpoint.parent.mkdir(parents=True, exist_ok=True)
        tmp = checkpoint.with_suffix('.tmp')
        torch.save(
            {
                'schema': SCHEMA,
                'weights': net.state_dict(),
                'optimizer': opt.state_dict(),
                'updates': steps,
                'episodes': seen + [episode_id],
            },
            tmp,
        )
        os.replace(tmp, checkpoint)
        with torch.no_grad():
            _, pred, _, _, _ = compute()
    result = {
        'schema': SCHEMA,
        'status': 'trained' if can_train else 'heldout_evaluation',
        'updated': can_train,
        'updates': steps,
        'loss_before_update': before,
        'loss_components': {
            'teacher_contact': float(teacher),
            'coordinate_anchor': float(anchor),
            'weak_outcome_proximity': float(weakloss),
        },
        'weak_outcome': provenance,
        'backbone_xyz': pred.detach().cpu().tolist(),
        'coordinate_unit': 'angstrom',
        'rendering': 'experimental student-adjusted Boltz backbone; ligand coordinates unchanged',
        'scope': 'Synthetic response is not measured binding; weak outcome supervision cannot establish treatment causality or clinical validity.',
        'sequence_modified': False,
        'teacher_weights_updated': False,
    }
    write_json(report_path, result)
    return result
