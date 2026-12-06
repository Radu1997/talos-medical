"""Separate adaptive conformal policies for externally reviewed study and structure errors.

Scores must be defined against independent ground truth before calibration. Never
update from model confidence, synthetic labels, or unreviewed model outputs.
"""

from dataclasses import dataclass, field
import math


@dataclass
class AdaptiveCoverage:
    domain: str
    alpha: float = 0.1
    gamma: float = 0.01
    minimum_calibration: int = 30
    scores: list[float] = field(default_factory=list)
    effective_alpha: float = None
    reviewed_ids: set[str] = field(default_factory=set)

    def __post_init__(self):
        if (
            self.domain not in ('study', 'structure')
            or not 0 < self.alpha < 1
            or not 0 < self.gamma < 1
            or self.minimum_calibration < 1
        ):
            raise ValueError('Invalid coverage policy configuration')
        if self.effective_alpha is None:
            self.effective_alpha = self.alpha

    def threshold(self):
        if len(self.scores) < self.minimum_calibration:
            return None
        rank = math.ceil((len(self.scores) + 1) * (1 - self.effective_alpha))
        if rank > len(self.scores):
            return math.inf
        return sorted(self.scores)[max(0, rank - 1)]

    def observe_review(self, item_id, score, *, independent_review, label_source):
        if not independent_review or label_source != 'independent_ground_truth':
            raise ValueError('An independent ground-truth review is required')
        if not item_id or item_id in self.reviewed_ids:
            raise ValueError('Review identity is missing or already used')
        if (
            isinstance(score, bool)
            or not isinstance(score, (int, float))
            or not math.isfinite(score)
            or score < 0
        ):
            raise ValueError('Score must be finite and nonnegative')
        threshold = self.threshold()
        covered = None if threshold is None else score <= threshold
        if covered is not None:
            self.effective_alpha = min(
                1.0, max(0.0, self.effective_alpha + self.gamma * (self.alpha - int(not covered)))
            )
        self.reviewed_ids.add(item_id)
        self.scores.append(float(score))
        return {
            'covered': covered,
            'calibration_count': len(self.scores),
            'effective_alpha': self.effective_alpha,
        }

    def report(self):
        threshold = self.threshold()
        return {
            'domain': self.domain,
            'status': 'uncalibrated' if threshold is None else 'calibrated_research',
            'calibration_count': len(self.scores),
            'target_coverage': 1 - self.alpha,
            'effective_alpha': self.effective_alpha,
            'threshold': threshold if threshold is not None and math.isfinite(threshold) else None,
            'threshold_unbounded': threshold is not None and math.isinf(threshold),
            'interpretation': 'Coverage requires a defined outcome, representative independent labels and evaluation; it does not establish clinical correctness.',
        }


ACI_SOURCE = (
    'https://papers.neurips.cc/paper_files/paper/2021/hash/0d441de75945e5acbc865406fc9a2559-Abstract.html'
)
BOLTZ_SOURCE = 'https://api.boltz.bio/docs/api/guides/predictions/'


def study_uncertainty(execution, policy=None):
    """Carry statistical study details without equating them to conformal coverage."""
    execution = execution if isinstance(execution, dict) else {}
    return {
        'policy': (policy or AdaptiveCoverage('study')).report(),
        'executed': bool(execution.get('executed_at')),
        'matched_n': execution.get('matched_n'),
        'comparator_n': execution.get('comparator_n'),
        'matched_wilson_95': execution.get('matched_wilson_95'),
        'comparator_wilson_95': execution.get('comparator_wilson_95'),
        'evidence_passage': execution.get('evidence_passage'),
        'source_id': execution.get('execution_id'),
        'reason': 'Cohort estimates and intervals do not establish causal effects or individual outcomes.',
        'method_source': ACI_SOURCE,
    }


def structure_uncertainty(prediction, policy=None):
    """Report actual model metrics only; no residue inference from global scores."""
    prediction = prediction if isinstance(prediction, dict) else {}
    metrics = prediction.get('confidence', {})
    if not isinstance(metrics, dict):
        metrics = {}
    allowed = ('complex_plddt', 'complex_iplddt', 'iptm', 'ligand_iptm', 'complex_pde', 'complex_ipde')
    metrics = {
        k: metrics[k]
        for k in allowed
        if isinstance(metrics.get(k), (int, float))
        and not isinstance(metrics[k], bool)
        and math.isfinite(metrics[k])
    }
    return {
        'policy': (policy or AdaptiveCoverage('structure')).report(),
        'prediction_status': prediction.get('status', 'not_run'),
        'global_confidence': metrics,
        'residue_heatmap': None,
        'reason': 'Residue-level prediction and independently calibrated error labels are required; global metrics cannot be projected onto residues.',
        'method_source': ACI_SOURCE,
        'model_metrics_source': BOLTZ_SOURCE,
    }
