"""Local, pinned NLI scoring. Evidence is the premise; the claim is the hypothesis."""
from dataclasses import asdict
import math
import os
from pathlib import Path

from onkorag.core.config import ClaimScorerCfg


class NLIScorer:
    def __init__(self, cfg=None, *, backend=None):
        self.cfg = cfg or ClaimScorerCfg()
        self.identity = {'backend': 'local_nli', **asdict(self.cfg),
                         'aggregation': 'min_citation_entailment_times_one_minus_contradiction/v1'}
        self.backend = backend
        self.model = self.tokenizer = None

    def _infer(self, premise, hypothesis):
        try:
            import torch
            from transformers import AutoTokenizer, AutoModelForSequenceClassification
        except ImportError:
            raise RuntimeError('Install NLI dependencies: python -m pip install -e ".[nli]"') from None
        if self.model is None:
            kw = dict(revision=self.cfg.revision, trust_remote_code=False,
                      local_files_only=self.cfg.local_files_only,
                      cache_dir=str(Path(__file__).resolve().parents[3] / 'data/models/claim-nli'))
            self.tokenizer = AutoTokenizer.from_pretrained(self.cfg.model, **kw)
            self.model = AutoModelForSequenceClassification.from_pretrained(self.cfg.model, **kw).to(os.getenv('ONKORAG_SCORER_DEVICE','cpu')).eval()
            mapping = {str(v).lower(): int(k) for k, v in self.model.config.id2label.items()}
            if set(mapping) != {'entailment', 'neutral', 'contradiction'}:
                self.model = None
                raise ValueError('NLI model must explicitly map entailment, neutral and contradiction labels')
            self.mapping = mapping
        encoded = self.tokenizer(premise, hypothesis, truncation=False, return_tensors='pt', verbose=False)
        limit = min(self.cfg.max_tokens, self.tokenizer.model_max_length,
                    getattr(self.model.config, 'max_position_embeddings', self.cfg.max_tokens))
        if encoded['input_ids'].shape[1] > limit:
            return None  # Never silently discard a negation or qualifier at the end.
        with torch.inference_mode():
            probabilities = self.model(**{k:v.to(self.model.device) for k,v in encoded.items()}).logits.softmax(dim=-1)[0].cpu().tolist()
        return {label: probabilities[index] for label, index in self.mapping.items()}

    def assess(self, claim, cited):
        result = {'score': 0., 'status': 'no_evidence', 'scorer': self.identity, 'citations': []}
        if not isinstance(claim, str) or not claim.strip() or not cited:
            return result
        scores = []
        for item in cited:
            if not item.text.strip():
                result['status'] = 'empty_evidence'
                return result
            probabilities = (self.backend or self._infer)(item.text, claim)
            if probabilities is None:
                result['status'] = 'input_too_long'
                return result
            if set(probabilities) != {'entailment', 'neutral', 'contradiction'} or any(
                type(v) not in (float, int) or not math.isfinite(v) or not 0 <= v <= 1 for v in probabilities.values()
            ) or not math.isclose(sum(probabilities.values()), 1., abs_tol=1e-5):
                raise ValueError('Invalid NLI probability distribution')
            scores.append(probabilities['entailment'] * (1 - probabilities['contradiction']))
            result['citations'].append({'id': item.id, **probabilities})
        result.update(score=min(scores), status='scored')
        return result

    def __call__(self, claim, cited):
        return self.assess(claim, cited)['score']


class MockSupportScorer:
    """Exact-substring fixture scorer; never selected for live inference."""
    identity = {'backend': 'mock_exact_extract', 'version': 1}

    def assess(self, claim, cited):
        score = float(bool(claim.strip()) and bool(cited) and all(claim.strip() in c.text for c in cited))
        return {'score': score, 'status': 'scored' if claim.strip() and cited else 'no_evidence',
                'scorer': self.identity, 'citations': []}

    def __call__(self, claim, cited):
        return self.assess(claim, cited)['score']
