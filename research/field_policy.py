"""Bounded, contextual per-field REINFORCE actions; no target values in state."""

import hashlib
import json
import numpy as np
from onkorag.agent.careplan_field_tree import field_levels
from onkorag.research.mii_torch import bundle_features

ACTIONS = ('retrieve_peers', 'inspect_history', 'seek_counterevidence', 'ask_clarification', 'stop')
FIELDS = tuple(n.path for level in field_levels() for n in level)


def explicit_treatment_line(bundle, case):
    """Read explicit line values, returning unknown for conflicting observations."""
    values = [getattr(case, 'treatment_line', None), bundle.get('treatment_line')]
    aliases = {'treatment-line', 'treatment_line', 'therapy-line', 'therapielinie'}

    def walk(obj):
        if isinstance(obj, dict):
            codes = obj.get('code', {}).get('coding', []) if isinstance(obj.get('code'), dict) else []
            if any(str(c.get('code', '')).casefold() in aliases for c in codes):
                values.append(obj.get('valueInteger', obj.get('valueQuantity', {}).get('value')))
            if str(obj.get('url', '')).rsplit('/', 1)[-1].casefold() in aliases:
                values.append(obj.get('valueInteger'))
            for v in obj.values():
                walk(v)
        elif isinstance(obj, list):
            for v in obj:
                walk(v)

    walk(bundle)
    parsed = set()
    for v in values:
        if v is None:
            continue
        try:
            number = float(v)
            if isinstance(v, bool) or not np.isfinite(number) or number < 0 or not number.is_integer():
                return None
            parsed.add(int(number))
        except (ValueError, TypeError):
            return None
    return next(iter(parsed)) if len(parsed) == 1 else None


class EmbeddingCache:
    """Content and encoder-weight keyed in-memory cache, shared across epochs."""

    def __init__(self):
        self.values = {}

    def get(self, bundle, adapter=None):
        revision = 'mii-hashed-features-v1/2048'
        if adapter is not None:
            revision = hashlib.sha256(
                adapter.bundle_projection.weight.detach().cpu().numpy().tobytes()
            ).hexdigest()
        key = hashlib.sha256((revision + json.dumps(bundle, sort_keys=True)).encode()).hexdigest()
        if key not in self.values:
            if adapter is None:
                vector = bundle_features(bundle)
            else:
                with adapter.torch.no_grad():
                    vector = adapter._project_bundles([bundle])[0].detach().cpu().numpy()
            vector = np.asarray(vector, dtype=float)
            if vector.ndim != 1 or not np.isfinite(vector).all():
                raise ValueError('Invalid patient embedding')
            self.values[key] = vector.copy()
        return self.values[key].copy(), key


class FieldActionPolicy:
    def __init__(self, learning_rate=0.03, seed=20261023):
        self.learning_rate = learning_rate
        self.weights = {}  # encoder dimensions may differ across installations
        self.baselines = {}
        self.rng = np.random.default_rng(seed)

    def features(self, embedding, field, treatment_line, missing, evidence, step):
        if field not in FIELDS:
            raise ValueError('Unknown careplan field')
        gaps = np.zeros(32)
        for gap in missing:
            gaps[int(hashlib.sha256(str(gap).encode()).hexdigest(), 16) % 32] = 1
        onehot = np.zeros(len(FIELDS))
        onehot[FIELDS.index(field)] = 1
        line = float(treatment_line) if treatment_line is not None else 0.0
        x = np.concatenate(
            (
                [1.0],
                embedding,
                onehot,
                gaps,
                [
                    min(line, 20) / 20,
                    float(treatment_line is None),
                    min(len(missing), 20) / 20,
                    min(len(evidence), 50) / 50,
                    float(any(e.get('source_type') == 'synthetic_careplan' for e in evidence)),
                    float(any(e.get('text') for e in evidence)),
                    step / 3,
                ],
            )
        )
        if not np.isfinite(x).all():
            raise ValueError('Non-finite field policy state')
        return x

    def choose(self, x, field, available, *, training=False):
        # The bounded caller may require evidence gathering before permitting stop.
        # Reject empty/unknown masks so softmax always has at least one valid action.
        available = set(available)
        if not available or not available.issubset(ACTIONS):
            raise ValueError('Action mask must contain known available actions')
        weights = self.weights.get(str(len(x)), np.zeros((len(x), len(ACTIONS))))
        logits = np.clip(x @ weights, -20, 20)
        mask = np.array([a in available for a in ACTIONS])
        logits[~mask] = -np.inf
        probs = np.exp(logits - logits.max())
        probs /= probs.sum()
        i = int(self.rng.choice(len(ACTIONS), p=probs)) if training else int(probs.argmax())
        return dict(
            field=field,
            action=ACTIONS[i],
            features=x.tolist(),
            probabilities=probs.tolist(),
            training=training,
        )

    def update(self, traces, before, after):
        updates = []
        for field in sorted({t['field'] for t in traces if t['training']}):
            steps = [t for t in traces if t['field'] == field and t['training']]
            pre, post = before.get(field, {}), after.get(field, {})
            reward = float(
                np.clip(
                    post.get('quality', 0)
                    - pre.get('quality', 0)
                    - 0.25 * post.get('unsupported', 0)
                    - 0.5 * post.get('contradiction', 0)
                    - 0.01 * len(steps),
                    -1,
                    1,
                )
            )
            baseline = self.baselines.get(field, 0.0)
            for t in steps:
                x = np.array(t['features'])
                grad = -np.array(t['probabilities'])
                grad[ACTIONS.index(t['action'])] += 1
                w = self.weights.setdefault(str(len(x)), np.zeros((len(x), len(ACTIONS))))
                w += self.learning_rate * (reward - baseline) * np.outer(x, grad) / len(steps)
            self.baselines[field] = 0.9 * baseline + 0.1 * reward
            updates.append(dict(field=field, reward=reward, steps=len(steps)))
        return updates

    def state(self):
        return dict(
            schema='field-actions/v1',
            actions=list(ACTIONS),
            fields=list(FIELDS),
            learning_rate=self.learning_rate,
            weights={k: v.tolist() for k, v in self.weights.items()},
            baselines=self.baselines.copy(),
            rng=self.rng.bit_generator.state,
        )

    @classmethod
    def restore(cls, state):
        if (
            state.get('schema') != 'field-actions/v1'
            or state.get('actions') != list(ACTIONS)
            or state.get('fields') != list(FIELDS)
        ):
            raise ValueError('Incompatible field action policy')
        obj = cls(state['learning_rate'])
        for k, v in state['weights'].items():
            a = np.asarray(v, dtype=float)
            if a.shape != (int(k), len(ACTIONS)) or not np.isfinite(a).all():
                raise ValueError('Invalid action weights')
            obj.weights[k] = a
        obj.baselines = dict(state['baselines'])
        obj.rng.bit_generator.state = state['rng']
        return obj
